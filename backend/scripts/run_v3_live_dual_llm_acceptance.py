"""LIVE UNMOCKED V3 DUAL-LLM ACCEPTANCE & BENCHMARK RUNNER (Phase N).

Executes the REAL QBankCTU V3 stack on local RTX 3060 6GB hardware with ZERO LLM mocks:
  - Real multi-format parsing (PDF, DOCX+OMML, Markdown+math+code+table, TXT CP1252)
  - Real Global Knowledge Map (domain-agnostic)
  - Real CPU BAAI/bge-m3 (1024-dim) + Okapi BM25 + RRF (k=60) + Real CPU BAAI/bge-reranker-v2-m3 Cross-Encoder
  - Real Google OR-Tools CP-SAT Blueprint Solver (`ortools_cpsat`)
  - Real Model A (`qwen3.5:4b`, Q4_K_M, Ollama) generating REAL questions across ALL 7 types (VN + EN)
  - Verified VRAM Unload (`keep_alive=0` + `/api/ps` check + live `nvidia-smi` + `psutil` RAM polling)
  - Real Model B (`gemma3:4b`, Q4_K_M, Ollama) running Answer-Free Evidence-Grounded Blind Solver +
    Grouped 71-Criterion QQAF Pedagogical Evaluator + Backend Hard Quality Gate
  - Real FastAPI HTTP `/api/v1/v3/*` E2E Happy Path & Negative Verification

Outputs complete raw telemetry and evidence to:
  docs/v3/14-benchmark/LIVE_DUAL_LLM_V3_EVIDENCE.json
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil
from docx import Document as DocxDocument
from docx.oxml import parse_xml
from fastapi.testclient import TestClient

REPO_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from core.dependencies import CurrentUser, require_teacher_or_admin
from main import app
from modules.evaluation.ollama_v3_clients import (
    OllamaBlindSolverClient,
    OllamaGeneratorV3Client,
    OllamaGroupedPedagogicalEvaluator,
    get_ollama_model_digest,
    get_ollama_running_models,
    unload_ollama_model_verified,
)
from modules.generation.blueprint import BlueprintRequest
from modules.generation.question_types_v3 import ChoiceOption
from modules.knowledge.extractor import OfficialCLO
from modules.rag.eval_metrics import LabeledRetrievalQuery, run_retrieval_ablation
from modules.rag.hybrid_v3 import RetrievalScope
from modules.v3_pipeline.orchestrator import V3PipelineOrchestrator, get_v3_orchestrator

OUT_FILE = REPO_DIR / "docs" / "v3" / "14-benchmark" / "LIVE_DUAL_LLM_V3_EVIDENCE.json"


def _sample_hw() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    vram_used_mb = None
    vram_total_mb = None
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
            text=True,
            timeout=5,
        ).strip()
        u, t = [int(x.strip()) for x in out.splitlines()[0].split(",")]
        vram_used_mb, vram_total_mb = u, t
    except Exception:
        pass
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "ram_used_gib": round(vm.used / (1024**3), 2),
        "ram_available_gib": round(vm.available / (1024**3), 2),
        "ram_percent": vm.percent,
        "vram_used_mib": vram_used_mb,
        "vram_total_mib": vram_total_mb,
    }


def _make_minimal_pdf(text: str) -> bytes:
    lines = [ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for ln in text.splitlines()]
    stream = "\n".join(["BT", "/F1 11 Tf", "50 750 Td", "14 TL"] + [f"({l}) Tj" if i == 0 else f"T* ({l}) Tj" for i, l in enumerate(lines)] + ["ET"]).encode("ascii", errors="replace")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [4 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        b"4 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents 5 0 R >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream\nendobj\n",
    ]
    buf = bytearray(b"%PDF-1.4\n")
    offs = [0]
    for o in objs:
        offs.append(len(buf))
        buf.extend(o)
    xref = len(buf)
    buf.extend(f"xref\n0 {len(offs)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offs[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(f"trailer\n<< /Size {len(offs)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(buf)


def main() -> None:
    t_start = time.perf_counter()
    hw_snapshots: list[dict[str, Any]] = [{"stage": "initial_baseline", **_sample_hw()}]

    print("[1/7] Initializing REAL V3PipelineOrchestrator (BGE-M3 CPU + BGE-Reranker-v2-M3 CPU + OR-Tools CP-SAT)...")
    orch = V3PipelineOrchestrator(
        generator_model="qwen3.5:4b",
        generator_family="qwen3.5",
        evaluator_model="gemma3:4b",
        evaluator_family="gemma3",
        use_real_bge_m3=True,
        use_real_reranker=True,
    )
    caps = orch.runtime_capabilities()
    print("  Capabilities:", json.dumps(caps, indent=2))
    hw_snapshots.append({"stage": "after_bge_m3_and_reranker_init", **_sample_hw()})

    # 2. Multi-format document ingestion via REAL FastAPI HTTP endpoint
    print("[2/7] Uploading 4 multi-format documents (MD, DOCX+OMML, PDF, TXT CP1252) via FastAPI /api/v1/v3/documents/upload...")
    md_doc_text = (
        "# Chương 1: Cấu trúc dữ liệu Ngăn xếp và Hàng đợi\n\n"
        "Ngăn xếp (Stack) là cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc vào sau ra trước (LIFO — Last In First Out). "
        "Hai phép toán cơ bản của ngăn xếp là push (đẩy phần tử vào đỉnh) và pop (lấy phần tử từ đỉnh), đều có độ phức tạp thời gian O(1).\n\n"
        "Hàng đợi (Queue) là cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc vào trước ra trước (FIFO — First In First Out), "
        "trong đó phần tử mới được thêm vào cuối hàng đợi (enqueue) và lấy ra ở đầu hàng đợi (dequeue).\n\n"
        "# Chương 2: Kinh tế vi mô — Độ co giãn của cầu theo giá\n\n"
        "$$ E_d = \\frac{\\%\\Delta Q}{\\%\\Delta P} $$\n\n"
        "Quy luật cầu phát biểu rằng khi giá hàng hóa tăng và các yếu tố khác không đổi (ceteris paribus), lượng cầu giảm xuống. "
        "Nếu giá trị tuyệt đối độ co giãn |Ed| > 1, cầu được gọi là co giãn theo giá và việc giảm giá sẽ làm tăng tổng doanh thu. "
        "Ngược lại, nếu |Ed| < 1, cầu kém co giãn và việc tăng giá sẽ làm tăng tổng doanh thu.\n\n"
        "# Chương 3: Nông nghiệp bền vững vùng Đồng bằng sông Cửu Long\n\n"
        "Kỹ thuật tưới ướt khô xen kẽ (Alternate Wetting and Drying — AWD) trong canh tác lúa vùng ĐBSCL giúp giảm phát thải khí mê-tan (CH4) từ 30% đến 48% đồng thời tiết kiệm nước tưới. "
        "Xâm nhập mặn làm tăng áp suất thẩm thấu trong đất, ức chế khả năng hút nước của rễ lúa.\n\n"
        "Quy trình áp dụng kỹ thuật tưới AWD gồm 4 bước tuần tự: (1) Lắp đặt ống nhựa đục lỗ đo mực nước trên ruộng, (2) Để ruộng khô tự nhiên cho đến khi mực nước hạ xuống 15 cm dưới mặt đất, (3) Bơm nước tưới ngập trở lại độ sâu 3–5 cm, và (4) Giữ lớp nước ổn định trong giai đoạn lúa trổ bông.\n\n"
        "# Chương 4: Kiểm định giả thuyết thống kê và Đánh giá mô hình\n\n"
        "Sai lầm loại I (Type I error, ký hiệu alpha) xảy ra khi bác bỏ giả thuyết không H0 mặc dù H0 đúng. "
        "Sai lầm loại II (Type II error, ký hiệu beta) xảy ra khi không bác bỏ H0 mặc dù H0 sai. "
        "Hệ số Cohen's Kappa đo lường mức độ đồng thuận giữa hai chuyên gia đánh giá sau khi đã hiệu chỉnh yếu tố ngẫu nhiên.\n\n"
        "# Chapter 5: Database Concurrency, Okapi BM25 and Reciprocal Rank Fusion\n\n"
        "PostgreSQL SELECT FOR UPDATE SKIP LOCKED allows concurrent workers to lease queued jobs atomically without blocking peer workers. "
        "Monotonic fencing tokens prevent split-brain writes from stale workers whose lease expired during a garbage collection pause.\n\n"
        "Okapi BM25 scores lexical relevance using term-frequency saturation parameter k1 (typically 1.2 to 2.0) and length normalization parameter b (0.75). "
        "Reciprocal Rank Fusion combines ranked lists using RRF(d) = sum(1 / (k + rank_i(d))) with default constant k = 60.\n\n"
        "| Algorithm | Average Complexity | Worst Complexity | Stable |\n"
        "|---|---|---|---|\n"
        "| Merge Sort | O(n log n) | O(n log n) | Yes |\n"
        "| Quick Sort | O(n log n) | O(n^2) | No |\n"
    )

    import io

    docx_buf = io.BytesIO()
    d = DocxDocument()
    d.add_heading("Chương 1: Vật lý Nhiệt và Công thức Khí lý tưởng", level=1)
    d.add_paragraph("Phương trình trạng thái khí lý tưởng liên hệ P * V = n * R * T với hằng số khí R = 8.314 J/(mol.K).")
    pm = d.add_paragraph()
    pm._element.append(
        parse_xml(
            '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
            "<m:oMath><m:r><m:t>E = m * c^2</m:t></m:r></m:oMath></m:oMathPara>"
        )
    )
    d.save(docx_buf)
    docx_bytes = docx_buf.getvalue()

    pdf_bytes = _make_minimal_pdf(
        "Chapter 1: Binary Search Tree\n"
        "In a Binary Search Tree (BST), all keys in the left subtree are smaller than the root.\n"
        "Worst-case search degrades from O(log n) to O(n) when the tree degenerates into a linked list."
    )
    txt_bytes = "Café résumé — Double-blind clinical trials conceal treatment allocation from both participants and assessors.\n".encode("cp1252")

    current_actor = {
        "user": CurrentUser(
            id="teacher-author",
            firebase_uid="fb-author",
            email="author@ctu.edu.vn",
            role="Teacher",
            is_active=True,
            permissions={"documents.manage_own", "questions.generate", "questions.review_subject", "exams.manage_own"},
        )
    }
    app.dependency_overrides[require_teacher_or_admin] = lambda: current_actor["user"]
    app.dependency_overrides[get_v3_orchestrator] = lambda: orch

    doc_summaries: list[dict[str, Any]] = []
    try:
        client = TestClient(app)
        for doc_id, fname, data, mime in [
            ("live-md-1", "multidisciplinary_v3.md", md_doc_text.encode("utf-8"), "text/markdown"),
            ("live-docx-1", "physics_omml.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
            ("live-pdf-1", "bst_course.pdf", pdf_bytes, "application/pdf"),
            ("live-txt-1", "clinical_cp1252.txt", txt_bytes, "text/plain"),
        ]:
            t0 = time.perf_counter()
            r = client.post(
                "/api/v1/v3/documents/upload",
                data={"subject_id": "subj-live-v3", "document_id": doc_id},
                files={"file": (fname, data, mime)},
            )
            assert r.status_code == 200, r.text
            row = r.json()
            row["http_latency_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            doc_summaries.append(row)
        main_ver_id = doc_summaries[0]["document_version_id"]
        print(f"  Uploaded 4 docs cleanly; main_ver_id={main_ver_id}, KUs={doc_summaries[0]['knowledge_units_count']}")

        # 3. Real 6-mode RAG Ablation WITH REAL BGE-M3 + REAL BGE-RERANKER-V2-M3 on CPU!
        print("[3/7] Running 6-mode RAG Ablation with REAL BAAI/bge-m3 + REAL BAAI/bge-reranker-v2-m3 (CPU)...")
        canonical_main = orch.documents[main_ver_id]
        scope = RetrievalScope(allowed_document_version_ids=[main_ver_id], subject_id="subj-live-v3")
        raw_q = [
            ("q01", "Nguyên tắc LIFO của ngăn xếp và độ phức tạp push pop", "LIFO"),
            ("q02", "hang doi FIFO enqueue dequeue", "FIFO"),
            ("q03", "Khi nào giảm giá làm tăng tổng doanh thu theo |Ed| > 1?", "|Ed| > 1"),
            ("q04", "Kỹ thuật tưới ướt khô xen kẽ AWD giảm bao nhiêu phần trăm CH4?", "30% đến 48%"),
            ("q05", "How do monotonic fencing tokens prevent split-brain writes?", "split-brain writes"),
            ("q06", "What is the Reciprocal Rank Fusion formula and default constant k?", "k = 60"),
        ]
        labeled = []
        for qid, qtxt, sub in raw_q:
            spans = [s.span_id for s in canonical_main.source_spans if sub in s.exact_text]
            if spans:
                labeled.append(LabeledRetrievalQuery(query_id=qid, query=qtxt, relevant_span_ids=spans, scope=scope))
        ablation = [r.model_dump() for r in run_retrieval_ablation(orch.retriever, labeled, k=3, context_budget_tokens=2000)]
        print(f"  6-mode RAG Ablation complete ({len(ablation)} modes); reranker active={orch.reranker.is_model_loaded if hasattr(orch.reranker, 'is_model_loaded') else 'checked'}")
        hw_snapshots.append({"stage": "after_real_rag_ablation_cpu", **_sample_hw()})

        # 4. Solve REAL Google OR-Tools CP-SAT Blueprint across ALL 7 Question Types!
        print("[4/7] Solving Blueprint via REAL Google OR-Tools CP-SAT across ALL 7 question types (10 slots: 8 VI + 2 EN)...")
        clos = [
            OfficialCLO(clo_id="clo-1", clo_code="CLO1", description="Giải thích cấu trúc dữ liệu, CSDL và truy xuất thông tin", bloom_target_min=1, bloom_target_max=4, keywords=["stack", "queue", "lifo", "fifo", "bm25", "rrf", "fencing"]),
            OfficialCLO(clo_id="clo-2", clo_code="CLO2", description="Vận dụng kiến thức kinh tế vi mô và nông nghiệp ĐBSCL", bloom_target_min=1, bloom_target_max=4, keywords=["cầu", "co giãn", "doanh thu", "awd", "mặn"]),
        ]
        bp_vi = orch.solve_blueprint(
            BlueprintRequest(
                subject_id="subj-live-v3",
                document_version_id=main_ver_id,
                total_questions=7,
                allowed_question_types=["TYPE-01", "TYPE-02", "TYPE-03", "TYPE-04", "TYPE-05", "TYPE-06", "TYPE-07"],
                type_quotas={"TYPE-01": 1, "TYPE-02": 1, "TYPE-03": 1, "TYPE-04": 1, "TYPE-05": 1, "TYPE-06": 1, "TYPE-07": 1},
                bloom_quotas={1: 1, 2: 2, 3: 3, 4: 1},
                max_questions_per_ku=3,
            ),
            official_clos=clos,
        )
        bp_en = orch.solve_blueprint(
            BlueprintRequest(
                subject_id="subj-live-v3",
                document_version_id=main_ver_id,
                total_questions=3,
                allowed_question_types=["TYPE-01", "TYPE-03", "TYPE-04"],
                type_quotas={"TYPE-01": 1, "TYPE-03": 1, "TYPE-04": 1},
                bloom_quotas={1: 1, 2: 2},
                max_questions_per_ku=3,
            ),
            official_clos=clos,
        )
        print(f"  Blueprint VI: solver={bp_vi.solver_backend}, status={bp_vi.status}, slots={len(bp_vi.items)}")
        print(f"  Blueprint EN: solver={bp_en.solver_backend}, status={bp_en.status}, slots={len(bp_en.items)}")

        # 5. Stage A — REAL LIVE Generation via Model A (`qwen3.5:4b`)
        print("[5/7] Stage A: Generating 10 REAL questions (all 7 types, 8 VI + 2 EN) via LIVE Ollama `qwen3.5:4b`...")
        unload_ollama_model_verified("gemma3:4b", orch.ollama_base_url)
        gen_client = OllamaGeneratorV3Client(model_name="qwen3.5:4b", model_family="qwen3.5", base_url=orch.ollama_base_url)
        t_gen0 = time.perf_counter()
        gen_vi = orch.generate_drafts_from_blueprint(
            blueprint=bp_vi,
            subject_id="subj-live-v3",
            document_version_id=main_ver_id,
            author_id="teacher-author",
            language="vi",
            generator_client=gen_client,
        )
        gen_en = orch.generate_drafts_from_blueprint(
            blueprint=bp_en,
            subject_id="subj-live-v3",
            document_version_id=main_ver_id,
            author_id="teacher-author",
            language="en",
            generator_client=gen_client,
        )
        gen_wall_sec = round(time.perf_counter() - t_gen0, 2)
        hw_snapshots.append({"stage": "during_model_a_qwen35_4b_resident", "ollama_ps": get_ollama_running_models(orch.ollama_base_url), **_sample_hw()})
        gen_unloaded = unload_ollama_model_verified("qwen3.5:4b", orch.ollama_base_url)
        hw_snapshots.append({"stage": "after_model_a_unloaded_verified", "unloaded_verified": gen_unloaded, "ollama_ps": get_ollama_running_models(orch.ollama_base_url), **_sample_hw()})

        all_gen_ids = gen_vi["question_ids"] + gen_en["question_ids"]
        print(f"  Model A generated {len(all_gen_ids)}/10 real DRAFT questions in {gen_wall_sec}s; unloaded_verified={gen_unloaded}")

        # Also create 2 intentional defect mutations from the first TYPE-01 generated question to test Model B defect catching!
        defect_ids: list[str] = []
        first_t1_id = next(
            (qid for qid in all_gen_ids if orch.lifecycle._store[qid].current_version().payload.question_type == "TYPE-01"),
            None,
        )
        if first_t1_id:
            base_q = orch.lifecycle._store[first_t1_id].current_version().payload
            wrong_opt = next(o.option_id for o in base_q.options if o.option_id != base_q.correct_option_id)
            d1 = base_q.model_copy(update={"question_id": "live-defect-wrong-key", "correct_option_id": wrong_opt})
            orch.lifecycle.create_draft(d1, author_id="teacher-author")
            defect_ids.append(d1.question_id)

            d2 = base_q.model_copy(
                update={
                    "question_id": "live-defect-aota-math",
                    "explanation": "Ta tính sai 20 / 5 = 9 nên đáp án D đúng.",
                    "options": [*base_q.options[:3], ChoiceOption(option_id="D", text="Tất cả các đáp án trên đều đúng", rationale="AOTA")],
                }
            )
            orch.lifecycle.create_draft(d2, author_id="teacher-author")
            defect_ids.append(d2.question_id)

        # 6. Stage B — REAL LIVE Independent Evaluation via Model B (`gemma3:4b`)
        print("[6/7] Stage B: Evaluating REAL questions + defects via LIVE Ollama `gemma3:4b` (Answer-Free Blind Solver + Grouped 71-Criterion QQAF)...")
        bs_client = OllamaBlindSolverClient(model_name="gemma3:4b", model_family="gemma3", base_url=orch.ollama_base_url)
        ped_client = OllamaGroupedPedagogicalEvaluator(model_name="gemma3:4b", model_family="gemma3", base_url=orch.ollama_base_url)

        eval_results: list[dict[str, Any]] = []
        t_eval0 = time.perf_counter()
        for qid in all_gen_ids + defect_ids:
            print(f"  Evaluating {qid} with gemma3:4b...")
            ev_out = orch.evaluate_question_version(
                question_id=qid,
                expected_version=1,
                enable_refinement=False,
                blind_solver=bs_client,
                pedagogical_evaluator=ped_client,
            )
            eval_results.append({
                "question_id": qid,
                "is_injected_defect": qid in defect_ids,
                "question_type": orch.lifecycle._store[qid].current_version().payload.question_type,
                "language": orch.lifecycle._store[qid].current_version().payload.language,
                "decision": ev_out["evaluation_decision"],
                "lifecycle_status": ev_out["lifecycle_status"],
                "weighted_score": ev_out["weighted_score"],
                "hard_gate_passed": ev_out["hard_gate_passed"],
                "hard_gate_blockers": ev_out["hard_gate_blockers"],
                "blind_agrees": ev_out["report"]["blind_comparison"]["agrees_with_key"],
                "blind_solvability": ev_out["report"]["blind_solver_result"]["solvability_status"],
                "evidence_verdict": ev_out["report"]["evidence_report"]["verdict"],
                "applicable_evaluated": sum(1 for c in ev_out["report"]["criterion_results"] if c["verdict"] != "NOT_APPLICABLE"),
                "unknown_count": sum(1 for c in ev_out["report"]["criterion_results"] if c["verdict"] == "UNKNOWN"),
                "fail_criteria": [c["criterion_id"] for c in ev_out["report"]["criterion_results"] if c["verdict"] == "FAIL"],
            })
        eval_wall_sec = round(time.perf_counter() - t_eval0, 2)
        hw_snapshots.append({"stage": "during_model_b_gemma3_4b_resident", "ollama_ps": get_ollama_running_models(orch.ollama_base_url), **_sample_hw()})
        eval_unloaded = unload_ollama_model_verified("gemma3:4b", orch.ollama_base_url)
        hw_snapshots.append({"stage": "after_model_b_unloaded_verified", "unloaded_verified": eval_unloaded, "ollama_ps": get_ollama_running_models(orch.ollama_base_url), **_sample_hw()})

        # 7. Real HTTP Happy Path on any real AI_VERIFIED question (AUTOMATED_WORKFLOW_TEST, NOT real lecturer!)
        print("[7/7] Running Live HTTP Happy Path on AI_VERIFIED real LLM question (if any passed Hard Gate)...")
        verified_ids = [r["question_id"] for r in eval_results if not r["is_injected_defect"] and r["decision"] == "AI_VERIFIED"]
        http_e2e_summary: dict[str, Any] = {
            "mode": "AUTOMATED_WORKFLOW_TEST",
            "ai_verified_real_llm_ids": verified_ids,
            "completed_to_exam_export": False,
        }
        if verified_ids:
            target_qid = verified_ids[0]
            current_actor["user"] = CurrentUser(
                id="teacher-lead-autotest",
                firebase_uid="fb-lead-auto",
                email="lead-autotest@ctu.edu.vn",
                role="Teacher",
                is_active=True,
                permissions={"questions.review_subject", "exams.manage_own"},
            )
            c_resp = client.post(f"/api/v1/v3/questions/{target_qid}/claim", json={"expected_version": 1})
            r_resp = client.post(
                f"/api/v1/v3/questions/{target_qid}/review",
                json={
                    "expected_version": 1,
                    "decision": "APPROVE",
                    "checklist": {
                        "verified_correct_answer": True,
                        "verified_source_evidence": True,
                        "verified_unambiguous_stem": True,
                        "verified_options_and_distractors": True,
                        "verified_clo_alignment": True,
                        "verified_bloom_and_predicted_difficulty": True,
                        "approved_for_designated_scope": True,
                    },
                    "comment": "AUTOMATED_WORKFLOW_TEST — verifying HTTP V3 lifecycle only (NOT human expert review).",
                },
            )
            b_resp = client.get("/api/v1/v3/bank/questions", params={"subject_id": "subj-live-v3"})
            ex_resp = client.post(
                "/api/v1/v3/exams/assemble",
                json={
                    "request": {
                        "exam_id": "exam-live-v3-1",
                        "subject_id": "subj-live-v3",
                        "title": "Live Dual-LLM V3 Acceptance Exam",
                        "total_questions": 1,
                    },
                    "variant_codes": ["101", "102"],
                },
            )
            exp_resp = client.post("/api/v1/v3/exams/exam-live-v3-1/export", json={"export_format": "MOODLE_XML"})
            http_e2e_summary.update({
                "target_question_id": target_qid,
                "claim_status": c_resp.status_code,
                "review_status": r_resp.status_code,
                "bank_count": b_resp.json().get("count", 0) if b_resp.status_code == 200 else 0,
                "exam_assemble_status": ex_resp.status_code,
                "exam_export_status": exp_resp.status_code,
                "export_bytes": len(exp_resp.json().get("content", "")) if exp_resp.status_code == 200 else 0,
                "completed_to_exam_export": (c_resp.status_code == 200 and r_resp.status_code == 200 and exp_resp.status_code == 200),
            })

        # Compute summary telemetry
        gen_tps = [h["tokens_per_sec"] for h in gen_client.history if h.get("tokens_per_sec", 0) > 0]
        gen_ttft = [h["ttft_ms"] for h in gen_client.history if h.get("ttft_ms", 0) > 0]
        bs_tps = [h["tokens_per_sec"] for h in bs_client.history if h.get("tokens_per_sec", 0) > 0]
        ped_tps = [h["tokens_per_sec"] for h in ped_client.history if h.get("tokens_per_sec", 0) > 0]

        payload = {
            "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "total_wall_seconds": round(time.perf_counter() - t_start, 2),
            "source_origin": "REAL_LLM_GENERATED_AND_EVALUATED_LIVE",
            "capabilities": caps,
            "models_verified": {
                "generator": {
                    "name": "qwen3.5:4b",
                    "family": "qwen3.5",
                    "digest": get_ollama_model_digest("qwen3.5:4b", orch.ollama_base_url),
                    "calls": len(gen_client.history),
                    "mean_tps": round(sum(gen_tps) / max(len(gen_tps), 1), 2),
                    "mean_ttft_ms": round(sum(gen_ttft) / max(len(gen_ttft), 1), 2),
                    "total_wall_sec": gen_wall_sec,
                    "unloaded_verified": gen_unloaded,
                },
                "evaluator": {
                    "name": "gemma3:4b",
                    "family": "gemma3",
                    "digest": get_ollama_model_digest("gemma3:4b", orch.ollama_base_url),
                    "blind_solver_calls": len(bs_client.history),
                    "pedagogical_batch_calls": len(ped_client.history),
                    "blind_mean_tps": round(sum(bs_tps) / max(len(bs_tps), 1), 2),
                    "pedagogical_mean_tps": round(sum(ped_tps) / max(len(ped_tps), 1), 2),
                    "total_wall_sec": eval_wall_sec,
                    "unloaded_verified": eval_unloaded,
                },
            },
            "hardware_snapshots": hw_snapshots,
            "document_uploads": doc_summaries,
            "rag_ablation_real_bge_m3_and_reranker": ablation,
            "blueprints": {
                "vi": {"solver_backend": bp_vi.solver_backend, "status": bp_vi.status, "slots": len(bp_vi.items), "coverage": bp_vi.coverage_summary},
                "en": {"solver_backend": bp_en.solver_backend, "status": bp_en.status, "slots": len(bp_en.items), "coverage": bp_en.coverage_summary},
            },
            "generation_summary": {"vi": gen_vi, "en": gen_en},
            "real_generated_questions": [
                orch.lifecycle._store[qid].current_version().payload.model_dump()
                for qid in all_gen_ids
            ],
            "evaluation_summary": {
                "total_evaluated": len(eval_results),
                "real_llm_evaluated": len(all_gen_ids),
                "injected_defects_evaluated": len(defect_ids),
                "decisions_real_llm": {
                    d: sum(1 for r in eval_results if not r["is_injected_defect"] and r["decision"] == d)
                    for d in sorted({r["decision"] for r in eval_results if not r["is_injected_defect"]})
                },
                "decisions_injected_defects": {
                    d: sum(1 for r in eval_results if r["is_injected_defect"] and r["decision"] == d)
                    for d in sorted({r["decision"] for r in eval_results if r["is_injected_defect"]})
                },
                "items": eval_results,
            },
            "http_e2e_happy_path": http_e2e_summary,
            "raw_generator_telemetry_samples": gen_client.history[:3],
            "raw_blind_solver_telemetry_samples": bs_client.history[:3],
            "raw_evaluator_telemetry_samples": ped_client.history[:4],
        }

        OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        OUT_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nDONE! Saved live Dual-LLM evidence to {OUT_FILE} ({OUT_FILE.stat().st_size:,d} bytes)")
        print("Decisions (real LLM):", payload["evaluation_summary"]["decisions_real_llm"])
        print("Decisions (defects):", payload["evaluation_summary"]["decisions_injected_defects"])
        print("HTTP E2E Happy Path:", http_e2e_summary)
    finally:
        app.dependency_overrides.clear()


if __name__ == "__main__":
    main()
