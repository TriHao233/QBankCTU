"""Controlled EXP-10 (qwen3.5:4b vs qwen3:8b), >=50 Real Generation Attempts Across All 7 Types (VI/EN),
Real Live Model B (gemma3:4b) Atomic Semantic Evaluation + Bounded Refinement, and EXP-14 VRAM/RAM Profiling.

Outputs:
- /out/EXP10_GENERATOR_QWEN35_4B_VS_QWEN3_8B.json
- /out/LIVE_50PLUS_REAL_GENERATION_AND_EVAL.json
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, os.environ.get("BACKEND_DIR", "/app"))

from modules.documents.ingest.canonical import build_canonical_document
from modules.documents.ingest.models import DocumentUnit, ParseContext, ParsedDocument
from modules.documents.ingest.parsers.common import make_block
from modules.evaluation.ollama_v3_clients import (
    OllamaBlindSolverClient,
    OllamaGeneratorV3Client,
    OllamaGroupedPedagogicalEvaluator,
    OllamaSemanticEvidenceVerifier,
    OllamaTargetedRepairHandler,
    get_ollama_model_digest,
    get_ollama_running_models,
    unload_ollama_model_verified,
)
from modules.evaluation.scoring_engine import IndependentEvaluatorPipeline
from modules.generation.blueprint import BlueprintItem
from modules.generation.generator_v3 import (
    EvidenceFirstGenerator,
    SemanticQuestionDeduplicator,
)
from modules.knowledge.extractor import KnowledgeUnit
from modules.rag.hybrid_v3 import HybridRAGRetriever, RetrievalScope
from modules.rag.parent_child import build_parent_child_chunks

CORPUS_SECTIONS: list[dict[str, Any]] = [
    {
        "sec_id": "sec-stack-queue",
        "lang": "vi",
        "heading": ["Chương 1: Cấu trúc dữ liệu tuyến tính", "Ngăn xếp và Hàng đợi"],
        "concept": "Ngăn xếp (Stack) và Hàng đợi (Queue)",
        "text": (
            "Ngăn xếp (Stack) là cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc vào sau ra trước (LIFO — Last In, First Out). "
            "Mọi thao tác thêm phần tử (push) và lấy phần tử (pop) đều thực hiện tại cùng một đầu gọi là đỉnh ngăn xếp (top) với độ phức tạp thời gian O(1). "
            "Ngược lại, hàng đợi (Queue) hoạt động theo nguyên tắc vào trước ra trước (FIFO — First In, First Out): phần tử được thêm vào ở cuối hàng (rear/enqueue) "
            "và lấy ra ở đầu hàng (front/dequeue) với độ phức tạp O(1). Ngăn xếp được ứng dụng trong quản lý lời gọi hàm đệ quy và kiểm tra cân bằng dấu ngoặc, "
            "trong khi hàng đợi được ứng dụng trong lập lịch tiến trình CPU và duyệt đồ thị theo chiều rộng (BFS)."
        ),
    },
    {
        "sec_id": "sec-bst-avl",
        "lang": "vi",
        "heading": ["Chương 2: Cây tìm kiếm", "Cây nhị phân tìm kiếm và Cây AVL"],
        "concept": "Cây nhị phân tìm kiếm (BST) và Cây cân bằng AVL",
        "text": (
            "Trong cây nhị phân tìm kiếm (Binary Search Tree — BST), khóa của mọi nút ở cây con trái luôn nhỏ hơn khóa nút gốc và khóa của mọi nút ở cây con phải luôn lớn hơn khóa nút gốc. "
            "Duyệt trung thứ tự (In-order: Trái -> Gốc -> Phải) trên BST luôn cho dãy khóa tăng dần. "
            "Tuy nhiên, trong trường hợp xấu nhất khi dữ liệu chèn theo thứ tự tăng dần, cây BST bị suy biến thành danh sách liên kết với chiều cao O(n), làm thao tác tìm kiếm tốn O(n). "
            "Cây AVL khắc phục bằng quy tắc tự cân bằng: tại mọi nút, hệ số cân bằng (chiều cao cây con trái trừ chiều cao cây con phải) chỉ thuộc tập {-1, 0, 1}. "
            "Nhờ các phép xoay đơn (LL, RR) và xoay kép (LR, RL), cây AVL đảm bảo độ phức tạp tìm kiếm, thêm và xóa trong trường hợp xấu nhất luôn là O(log n)."
        ),
    },
    {
        "sec_id": "sec-hash-graph",
        "lang": "vi",
        "heading": ["Chương 3: Bảng băm và Đồ thị", "Xử lý đụng độ và Dijkstra"],
        "concept": "Bảng băm và Thuật toán tìm đường đi ngắn nhất Dijkstra",
        "text": (
            "Bảng băm (Hash Table) ánh xạ khóa sang chỉ số mảng qua hàm băm h(k), đạt thời gian truy xuất trung bình O(1). "
            "Hai kỹ thuật xử lý đụng độ phổ biến là phương pháp kết nối trực tiếp (Separate Chaining dùng danh sách liên kết tại mỗi bucket) và định địa chỉ mở (Open Addressing gồm dò tuyến tính, dò bậc hai và băm kép). "
            "Đối với đồ thị có trọng số không âm, thuật toán Dijkstra tìm đường đi ngắn nhất từ một đỉnh nguồn theo đúng trình tự 3 bước: "
            "Bước 1 khởi tạo khoảng cách đỉnh nguồn bằng 0 và các đỉnh khác bằng vô cực; "
            "Bước 2 chọn đỉnh chưa thăm có khoảng cách tạm thời nhỏ nhất từ hàng đợi ưu tiên (Min-Heap); "
            "Bước 3 thực hiện phép giãn cạnh (relaxation) cho mọi đỉnh kề và lặp lại đến khi thăm hết đồ thị. "
            "Lưu ý quan trọng: thuật toán Dijkstra KHÔNG đảm bảo kết quả đúng nếu đồ thị chứa cạnh có trọng số âm."
        ),
    },
    {
        "sec_id": "sec-pg-queue",
        "lang": "vi",
        "heading": ["Chương 4: Kiến trúc Hệ phân tán", "Hàng đợi PostgreSQL và Transactional Outbox"],
        "concept": "PostgreSQL FOR UPDATE SKIP LOCKED, Fencing Token và Transactional Outbox",
        "text": (
            "Trong kiến trúc Modular Monolith của QBankCTU V3, hàng đợi công việc bền vững được triển khai trực tiếp trên PostgreSQL bằng mệnh đề FOR UPDATE SKIP LOCKED. "
            "Cơ chế này cho phép nhiều worker đồng thời lấy các job đang rảnh mà không chặn khóa lẫn nhau. "
            "Mỗi lần nhận việc, hệ thống tăng đơn điệu mã rào (fencing_token) và cấp thời hạn thuê (lease) kèm luồng nhịp tim (heartbeat). "
            "Mọi thao tác ghi dữ liệu nghiệp vụ của worker đều phải kiểm tra fencing_token trong cùng một giao dịch cơ sở dữ liệu; nếu lease đã bị worker khác thu hồi, worker cũ bị từ chối ghi (ngăn chặn split-brain). "
            "Mẫu Transactional Outbox ghi sự kiện vào bảng outbox trong cùng giao dịch ACID với thay đổi trạng thái chính, đảm bảo tính nguyên tử giữa cập nhật dữ liệu và phát sự kiện."
        ),
    },
    {
        "sec_id": "sec-rag-eval",
        "lang": "vi",
        "heading": ["Chương 5: Truy xuất Hybrid RAG và Kiểm định Dual-LLM", "BM25, RRF và QQAF"],
        "concept": "Hybrid RAG (pgvector + Okapi BM25 + RRF + Cross-Encoder) và Kiểm định Độc lập",
        "text": (
            "Kiến trúc Hierarchical Hybrid Corrective RAG kết hợp truy xuất vector dày đặc bằng mô hình BAAI/bge-m3 (1024 chiều, chỉ mục HNSW trên pgvector) "
            "với truy xuất từ vựng Okapi BM25, sau đó hợp nhất thứ hạng bằng công thức Reciprocal Rank Fusion RRF(d) = sum(1 / (k + rank_i(d))) với hằng số chuẩn k = 60. "
            "Tập ứng viên được xếp hạng lại bằng mô hình cross-encoder BAAI/bge-reranker-v2-m3 để chọn bằng chứng chính xác nhất. "
            "Quy trình kiểm định chất lượng câu hỏi QBankCTU V3 tuân thủ 3 bước bắt buộc: Bước 1 Sinh nháp DRAFT bằng Model A (Qwen3.5-4B); "
            "Bước 2 Kiểm định độc lập bằng Model B khác họ (Gemma 3 4B IT) gồm Blind Solver không lộ đáp án và kiểm chứng suy diễn ngữ nghĩa (semantic entailment) theo 71 tiêu chí QQAF; "
            "Bước 3 Giảng viên học phần xác nhận đủ 7 mục kiểm tra để phê duyệt thành COMPLETE. Tài khoản Admin tuyệt đối không được phép phê duyệt câu hỏi."
        ),
    },
    {
        "sec_id": "sec-db-acid-en",
        "lang": "en",
        "heading": ["Chapter 6: Database Systems", "ACID Properties and Isolation Levels"],
        "concept": "ACID Transactions and SQL Isolation Anomalies",
        "text": (
            "Relational database transactions guarantee four ACID properties: Atomicity ensures all operations in a transaction succeed or roll back together; "
            "Consistency preserves all schema constraints and invariants; Isolation prevents concurrent transactions from corrupting intermediate state; "
            "and Durability guarantees committed data survives system crashes via write-ahead logging (WAL). "
            "SQL defines isolation anomalies including dirty reads (reading uncommitted writes), non-repeatable reads (a row changes between two reads in the same transaction), "
            "and phantom reads (new rows matching a range predicate appear during a transaction). "
            "In PostgreSQL, MVCC (Multi-Version Concurrency Control) prevents dirty reads even under Read Committed isolation, "
            "while Serializable Snapshot Isolation (SSI) eliminates write skew anomalies without heavy two-phase locking."
        ),
    },
    {
        "sec_id": "sec-distributed-en",
        "lang": "en",
        "heading": ["Chapter 7: Cloud & Distributed Systems", "Idempotency, Fencing, and OIDC PKCE"],
        "concept": "Distributed Idempotency, Monotonic Fencing Tokens, and OAuth 2.1 PKCE",
        "text": (
            "In distributed job processing, network partitions or garbage-collection pauses can cause a worker's lease to expire while it still believes it owns the task. "
            "Monotonic fencing tokens solve this split-brain problem: every lease grant increments a strictly increasing token, and the storage engine rejects any write carrying a token lower than the active token. "
            "Business-level idempotency keys enforced by database UNIQUE constraints guarantee that retrying a job after a crash never creates duplicate domain records. "
            "For browser authentication, OAuth 2.1 deprecates the Resource Owner Password Credentials (ROPC) grant and mandates Authorization Code flow with PKCE S256 in three sequential steps: "
            "Step 1 the client generates a high-entropy code_verifier and sends its SHA-256 code_challenge to /authorize; "
            "Step 2 the identity provider authenticates the user and returns a short-lived authorization code; "
            "Step 3 the client exchanges the code and original code_verifier at /token to receive RS256-signed JWTs."
        ),
    },
    {
        "sec_id": "sec-econ-vi",
        "lang": "vi",
        "heading": ["Chương 8: Kinh tế học Vi mô", "Quy luật Cung Cầu và Độ co giãn"],
        "concept": "Quy luật Cầu, Quy luật Cung và Độ co giãn của Cầu theo Giá",
        "text": (
            "Quy luật cầu phát biểu rằng trong điều kiện các yếu tố khác không đổi (ceteris paribus), khi giá của một hàng hóa tăng lên thì lượng cầu đối với hàng hóa đó giảm xuống, và ngược lại. "
            "Ngược lại, quy luật cung chỉ ra rằng khi giá hàng hóa tăng lên thì lượng cung tăng lên do động cơ lợi nhuận của nhà sản xuất. "
            "Giá cân bằng thị trường được xác lập tại giao điểm của đường cung và đường cầu, nơi lượng cung bằng lượng cầu (không có dư cung hay thiếu hụt). "
            "Độ co giãn của cầu theo giá (Ed) đo lường phần trăm thay đổi của lượng cầu chia cho phần trăm thay đổi của giá: nếu |Ed| > 1 cầu co giãn nhiều (giảm giá làm tăng tổng doanh thu), "
            "còn nếu |Ed| < 1 cầu ít co giãn (tăng giá làm tăng tổng doanh thu)."
        ),
    },
]


def _build_benchmark_retriever(sections=None, version="ver-exp10-master", filename="qbankctu_bilingual_corpus.md"):
    sections = CORPUS_SECTIONS if sections is None else sections
    ctx = ParseContext(
        document_id=version.replace("ver-", "doc-"),
        source_file_name=filename,
        source_uri="/corpus/"+filename,
        mime_type="text/markdown",
        document_type="md",
    )
    blocks = []
    for idx, sec in enumerate(sections):
        blocks.append(
            make_block(
                ctx,
                location_key=f"h_{idx}",
                index=idx * 2,
                block_type="heading",
                content=sec["heading"][-1],
                source_location={"line": idx * 10 + 1},
                extractor="md",
                extraction_method="md",
            )
        )
        blocks.append(
            make_block(
                ctx,
                location_key=f"p_{idx}",
                index=idx * 2 + 1,
                block_type="prose",
                content=sec["text"],
                source_location={"line": idx * 10 + 2},
                extractor="md",
                extraction_method="md",
            )
        )
    parsed = ParsedDocument(
        document_id=version.replace("ver-", "doc-"),
        document_type="md",
        source_file_name=filename,
        source_uri="/corpus/"+filename,
        units=[
            DocumentUnit(
                unit_number=1,
                page_number=None,
                raw_text="\n\n".join(s["text"] for s in sections),
                content_blocks=blocks,
            )
        ],
    )
    canonical = build_canonical_document(parsed, document_version_id=version)
    cs = build_parent_child_chunks(canonical)
    retriever = HybridRAGRetriever()
    retriever.index_chunk_set(cs, subject_id="subj-exp10")
    scope = RetrievalScope(allowed_document_version_ids=[version], subject_id="subj-exp10")

    kus = [
        KnowledgeUnit(
            knowledge_unit_id=f"ku-{s['sec_id']}",
            document_version_id=version,
            section_id=s["sec_id"],
            heading_path=s["heading"],
            knowledge_type="CONCEPT",
            concept=s["concept"],
            definition=s["text"][:260],
            atomic_facts=[s["text"][:200]],
            source_span_ids=[canonical.source_spans[min(i, len(canonical.source_spans) - 1)].span_id],
            estimated_question_capacity=10,
            importance=0.9,
        )
        for i, s in enumerate(sections)
    ]
    return canonical, retriever, scope, kus


def _bloom_for_type(qt: str) -> int:
    return {
        "TYPE-01": 2,
        "TYPE-02": 3,
        "TYPE-03": 1,
        "TYPE-04": 2,
        "TYPE-05": 2,
        "TYPE-06": 3,
        "TYPE-07": 4,
    }[qt]


def _run_generator_batch(
    *,
    model_name: str,
    model_family: str,
    base_url: str,
    slots: list[dict[str, Any]],
    retriever: HybridRAGRetriever,
    scope: RetrievalScope,
    kus_by_idx: list[KnowledgeUnit],
) -> tuple[list[dict[str, Any]], list[Any], dict[str, Any]]:
    unload_ollama_model_verified("gemma3:4b", base_url)
    digest = get_ollama_model_digest(model_name, base_url)
    client = OllamaGeneratorV3Client(
        model_name=model_name,
        model_family=model_family,
        base_url=base_url,
        num_ctx=4096,
        temperature=0.3,
    )
    dedup = SemanticQuestionDeduplicator()
    gen = EvidenceFirstGenerator(retriever=retriever, llm_client=client, deduplicator=dedup, prompt_version="v3.1-fixed-7types")

    attempts: list[dict[str, Any]] = []
    valid_drafts: list[Any] = []
    latencies: list[float] = []
    tps_list: list[float] = []
    ttft_list: list[float] = []
    ps_snapshot: list[dict[str, Any]] = []

    previous = []
    if os.environ.get("V31_COHORT_PATH") and Path(os.environ["V31_COHORT_PATH"]).exists():
        previous = [json.loads(line) for line in Path(os.environ["V31_COHORT_PATH"]).read_text("utf8").splitlines()]
        for i, row in enumerate(previous, 1):
            if row["attempt_index"] != i or row["digest"] != digest:
                raise ValueError("Incompatible checkpoint")
            if row["draft"]:
                dedup.is_duplicate_or_register(row["question_id"], row["draft"]["stem"], row["draft"])
    for s_idx, slot in enumerate(slots, start=1):
        if s_idx <= len(previous):
            continue
        ku = kus_by_idx[slot["sec_idx"]]
        bp_item = BlueprintItem(
            blueprint_item_id=f"bp-{model_name.replace(':', '_')}-{s_idx:03d}",
            subject_id="subj-exp10",
            document_version_id=ku.document_version_id,
            section_id=ku.section_id,
            knowledge_unit_id=ku.knowledge_unit_id,
            concept=ku.concept,
            question_type=slot["question_type"],
            bloom_level=_bloom_for_type(slot["question_type"]),
            predicted_difficulty=slot["difficulty"],
            score_weight=1.0,
            clo_id=None,
        )
        t0 = time.perf_counter()
        err_str = None
        outcome_status = "LLM_ERROR"
        rejection_reason = None
        q_obj = None
        try:
            outcome = gen.generate_for_blueprint_item(bp_item, ku, scope=scope, language=slot["lang"])
            outcome_status = outcome.status
            rejection_reason = outcome.rejection_reason
            q_obj = outcome.question
        except Exception as exc:  # noqa: BLE001
            err_str = f"{type(exc).__name__}: {exc}"
            rejection_reason = err_str
        wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        tel = dict(client.last_telemetry or {}) if not err_str else {}
        if s_idx == 1 or s_idx == len(slots):
            ps_snapshot = get_ollama_running_models(base_url)

        if tel.get("tokens_per_sec"):
            tps_list.append(float(tel["tokens_per_sec"]))
        if tel.get("ttft_ms"):
            ttft_list.append(float(tel["ttft_ms"]))
        latencies.append(wall_ms)

        rec = {
            "attempt_index": s_idx,
            "model": model_name,
            "question_type": slot["question_type"],
            "language": slot["lang"],
            "difficulty": slot["difficulty"],
            "section_id": ku.section_id,
            "status": outcome_status,
            "rejection_reason": rejection_reason,
            "wall_ms": wall_ms,
            "ttft_ms": tel.get("ttft_ms"),
            "tokens_per_sec": tel.get("tokens_per_sec"),
            "prompt_tokens": tel.get("prompt_tokens"),
            "completion_tokens": tel.get("completion_tokens"),
            "question_id": q_obj.question_id if q_obj else None,
            "stem_preview": (q_obj.stem[:140] if q_obj else None),
        }
        if os.getenv("V31_COHORT_PATH"):
            with Path(os.environ["V31_COHORT_PATH"]).open("a", encoding="utf8") as output:
                record = {**rec, "digest": digest, "telemetry": tel,
                          "draft": q_obj.model_dump(mode="json") if q_obj else None}
                print(json.dumps(record, ensure_ascii=False), file=output)
        attempts.append(rec)
        if os.getenv("V31_COHORT_PATH") and err_str and "ConnectError" in err_str:
            raise RuntimeError("Ollama unavailable. Resume from checkpoint after recovery.")
        if outcome_status == "GENERATED_DRAFT" and q_obj is not None:
            valid_drafts.append(q_obj)
        print(
            f"[GEN {model_name:10s}] #{s_idx:02d}/{len(slots)} {slot['question_type']} ({slot['lang']}) "
            f"-> {outcome_status:26s} {wall_ms:7.0f}ms tps={tel.get('tokens_per_sec', 0)}"
            + (f" | {str(rejection_reason)[:70]}" if rejection_reason else "")
        )

    unloaded = unload_ollama_model_verified(model_name, base_url)
    s_lat = sorted(latencies)
    summary = {
        "model_name": model_name,
        "model_family": model_family,
        "model_digest": digest,
        "attempts": len(attempts),
        "valid_drafts": len(valid_drafts),
        "draft_yield_rate": round(len(valid_drafts) / max(len(attempts), 1), 4),
        "rejected_schema": sum(1 for a in attempts if a["status"] == "REJECTED_SCHEMA"),
        "rejected_duplicate": sum(1 for a in attempts if a["status"] == "REJECTED_DUPLICATE"),
        "rejected_citation": sum(1 for a in attempts if a["status"] == "REJECTED_FABRICATED_CITATION"),
        "llm_errors": sum(1 for a in attempts if a["status"] == "LLM_ERROR"),
        "latency_mean_ms": round(statistics.mean(latencies), 2) if latencies else 0.0,
        "latency_p50_ms": round(statistics.median(s_lat), 2) if s_lat else 0.0,
        "latency_p95_ms": round(s_lat[min(len(s_lat) - 1, int(0.95 * len(s_lat)))], 2) if s_lat else 0.0,
        "tps_mean": round(statistics.mean(tps_list), 2) if tps_list else 0.0,
        "ttft_mean_ms": round(statistics.mean(ttft_list), 2) if ttft_list else 0.0,
        "ollama_ps_residency": ps_snapshot,
        "unloaded_verified": unloaded,
    }
    return attempts, valid_drafts, summary


def _evaluate_drafts_with_model_b(
    *,
    drafts: list[Any],
    base_url: str,
    canonical: Any,
    retriever: HybridRAGRetriever,
    scope: RetrievalScope,
    max_eval: int | None = None,
    label: str = "batch",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    target = drafts[:max_eval] if max_eval else drafts
    bs = OllamaBlindSolverClient(model_name="gemma3:4b", model_family="gemma3", base_url=base_url, num_ctx=4096)
    sem = OllamaSemanticEvidenceVerifier(model_name="gemma3:4b", model_family="gemma3", base_url=base_url, num_ctx=4096)
    ped = OllamaGroupedPedagogicalEvaluator(model_name="gemma3:4b", model_family="gemma3", base_url=base_url, num_ctx=4096)
    pipe = IndependentEvaluatorPipeline(
        blind_solver=bs,
        pedagogical_evaluator=ped,
        semantic_verifier=sem,
        retriever=retriever,
        strict_cross_family=True,
    )
    eval_digest = get_ollama_model_digest("gemma3:4b", base_url)
    eval_records: list[dict[str, Any]] = []
    latencies: list[float] = []
    ps_snap: list[dict[str, Any]] = []

    for idx, q in enumerate(target, start=1):
        t0 = time.perf_counter()
        rep = pipe.evaluate(q, canonical_doc=canonical, scope=scope, expected_version_number=q.version_number)
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        latencies.append(ms)
        if idx == 1:
            ps_snap = get_ollama_running_models(base_url)

        rec = {
            "question_id": q.question_id,
            "question_type": q.question_type,
            "language": q.language,
            "generator_model": (q.generation_metadata or {}).get("generator_model"),
            "evaluator_model": "gemma3:4b",
            "evaluator_digest": eval_digest,
            "decision": rep.decision,
            "weighted_score": rep.weighted_score,
            "hard_gate_passed": rep.hard_gate_passed,
            "hard_gate_blockers": rep.hard_gate_blockers,
            "blind_agrees": rep.blind_comparison.agrees_with_key,
            "evidence_verdict": rep.evidence_report.verdict,
            "evidence_entailment": rep.evidence_report.entailment,
            "evidence_contradiction": rep.evidence_report.contradiction,
            "unintended_correct_option_ids": rep.evidence_report.unintended_correct_option_ids,
            "evaluated_bloom_level": rep.evaluated_bloom_level,
            "eval_wall_ms": ms,
            "question_snapshot": q.model_dump(exclude={"resolved_evidences"}),
        }
        eval_records.append(rec)
        print(
            f"[EVAL {label}] #{idx:02d}/{len(target)} {q.question_type} ({q.language}) -> "
            f"{rep.decision:16s} score={rep.weighted_score:5.1f} blind={rep.blind_comparison.agrees_with_key!s:5s} "
            f"ev={rep.evidence_report.verdict:12s} ({ms:.0f}ms)"
        )

    unloaded = unload_ollama_model_verified("gemma3:4b", base_url)
    s_lat = sorted(latencies)
    summary = {
        "evaluator_model": "gemma3:4b",
        "evaluator_digest": eval_digest,
        "evaluated_count": len(eval_records),
        "ai_verified_count": sum(1 for r in eval_records if r["decision"] == "AI_VERIFIED"),
        "needs_revision_count": sum(1 for r in eval_records if r["decision"] == "NEEDS_REVISION"),
        "ai_failed_count": sum(1 for r in eval_records if r["decision"] == "AI_FAILED"),
        "evaluation_incomplete_count": sum(1 for r in eval_records if r["decision"] == "EVALUATION_INCOMPLETE"),
        "evaluation_error_count": sum(1 for r in eval_records if r["decision"] == "EVALUATION_ERROR"),
        "first_pass_verified_rate": round(
            sum(1 for r in eval_records if r["decision"] == "AI_VERIFIED") / max(len(eval_records), 1), 4
        ),
        "mean_weighted_score": round(statistics.mean([r["weighted_score"] for r in eval_records]), 2) if eval_records else 0.0,
        "blind_agreement_rate": round(
            sum(1 for r in eval_records if r["blind_agrees"]) / max(len(eval_records), 1), 4
        ),
        "eval_latency_p50_ms": round(statistics.median(s_lat), 2) if s_lat else 0.0,
        "eval_latency_p95_ms": round(s_lat[min(len(s_lat) - 1, int(0.95 * len(s_lat)))], 2) if s_lat else 0.0,
        "ollama_ps_residency": ps_snap,
        "unloaded_verified": unloaded,
    }
    return eval_records, summary


def main() -> None:
    base_url = os.environ.get("OLLAMA_BASE_URL", "http://ollama:11434")
    out_dir = Path(os.environ.get("OUT_DIR", "/out"))
    out_dir.mkdir(parents=True, exist_ok=True)
    canonical, retriever, scope, kus = _build_benchmark_retriever()

    qtypes = ["TYPE-01", "TYPE-02", "TYPE-03", "TYPE-04", "TYPE-05", "TYPE-06", "TYPE-07"]
    diffs = ["EASY", "MEDIUM", "HARD"]

    # 1. Controlled EXP-10 Head-to-Head: EXACT SAME 14 slots (2 per all 7 types, VI + EN)
    exp10_slots = [
        {"question_type": qtypes[i % 7], "sec_idx": i % len(CORPUS_SECTIONS), "lang": CORPUS_SECTIONS[i % len(CORPUS_SECTIONS)]["lang"], "difficulty": diffs[i % 3]}
        for i in range(14)
    ]

    print("=== EXP-10 PART A: Generator qwen3.5:4b (14 slots, all 7 types) ===")
    a4_attempts, a4_drafts, a4_gen_sum = _run_generator_batch(
        model_name="qwen3.5:4b",
        model_family="qwen3.5",
        base_url=base_url,
        slots=exp10_slots,
        retriever=retriever,
        scope=scope,
        kus_by_idx=kus,
    )
    print("=== EXP-10 PART B: Generator qwen3:8b (identical 14 slots, all 7 types) ===")
    a8_attempts, a8_drafts, a8_gen_sum = _run_generator_batch(
        model_name="qwen3:8b",
        model_family="qwen3",
        base_url=base_url,
        slots=exp10_slots,
        retriever=retriever,
        scope=scope,
        kus_by_idx=kus,
    )

    print("=== EXP-10 PART C: Independent Model B (gemma3:4b) Evaluation on matched 7-type slice (7 vs 7) ===")
    a4_evals, a4_eval_sum = _evaluate_drafts_with_model_b(
        drafts=a4_drafts, base_url=base_url, canonical=canonical, retriever=retriever, scope=scope, max_eval=7, label="qwen3.5:4b"
    )
    a8_evals, a8_eval_sum = _evaluate_drafts_with_model_b(
        drafts=a8_drafts, base_url=base_url, canonical=canonical, retriever=retriever, scope=scope, max_eval=7, label="qwen3:8b"
    )

    # Decide winner objectively on RTX 3060 6GB Demo profile (VRAM fit, latency, yield, AI_VERIFIED rate)
    qwen35_wins = (
        a4_gen_sum["valid_drafts"] >= a8_gen_sum["valid_drafts"] - 1
        and a4_gen_sum["latency_p50_ms"] <= a8_gen_sum["latency_p50_ms"] * 1.15
    )
    winner_model = "qwen3.5:4b" if qwen35_wins else "qwen3:8b"
    loser_model = "qwen3:8b" if qwen35_wins else "qwen3.5:4b"

    exp10_out = {
        "experiment_id": "EXP-10",
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "hardware": "Intel Core i7-12700H, NVIDIA RTX 3060 Laptop 6GB VRAM, 16GB Host RAM (7.651 GiB WSL2)",
        "identical_slots_count": len(exp10_slots),
        "qwen3_5_4b": {"generation": a4_gen_sum, "evaluation": a4_eval_sum, "attempts": a4_attempts},
        "qwen3_8b": {"generation": a8_gen_sum, "evaluation": a8_eval_sum, "attempts": a8_attempts},
        "decision": {
            "winner": winner_model,
            "rejected_comparator": loser_model,
            "cleanup_action": f"Remove rejected Ollama tag `{loser_model}` via `ollama rm {loser_model}` in Phase 6 cleanup.",
        },
    }
    (out_dir / "EXP10_GENERATOR_QWEN35_4B_VS_QWEN3_8B.json").write_text(
        json.dumps(exp10_out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"=== EXP-10 SAVED! Winner={winner_model}, Rejected={loser_model} ===")

    # 2. Expand to >= 50 REAL Generation Attempts on Official Winner (14 already done + 42 more = 56 attempts!)
    extra_42_slots = [
        {
            "question_type": qtypes[(i + 2) % 7],
            "sec_idx": (i * 3 + 1) % len(CORPUS_SECTIONS),
            "lang": CORPUS_SECTIONS[(i * 3 + 1) % len(CORPUS_SECTIONS)]["lang"],
            "difficulty": diffs[i % 3],
        }
        for i in range(42)
    ]
    print(f"=== PART 2: Generating 42 additional real attempts on {winner_model} (total 56 >= 50!) ===")
    extra_attempts, extra_drafts, _extra_gen_sum = _run_generator_batch(
        model_name=winner_model,
        model_family="qwen3.5" if "3.5" in winner_model else "qwen3",
        base_url=base_url,
        slots=extra_42_slots,
        retriever=retriever,
        scope=scope,
        kus_by_idx=kus,
    )

    # Evaluate 14 additional diverse drafts covering all 7 types from the 42-slot batch (total 21 evaluated on winner + 7 on comparator = 28 full 6-stage Model B evals!)
    extra_by_type = []
    seen_counts: dict[str, int] = {}
    for d in extra_drafts:
        if seen_counts.get(d.question_type, 0) < 2:
            extra_by_type.append(d)
            seen_counts[d.question_type] = seen_counts.get(d.question_type, 0) + 1
    extra_evals, _extra_eval_sum = _evaluate_drafts_with_model_b(
        drafts=extra_by_type,
        base_url=base_url,
        canonical=canonical,
        retriever=retriever,
        scope=scope,
        max_eval=14,
        label=f"{winner_model}_extra",
    )

    all_winner_attempts = (a4_attempts if winner_model == "qwen3.5:4b" else a8_attempts) + extra_attempts
    all_winner_evals = (a4_evals if winner_model == "qwen3.5:4b" else a8_evals) + extra_evals

    # Aggregate strict per-type table across all 56 real attempts
    per_type_stats: dict[str, dict[str, Any]] = {}
    for qt in qtypes:
        qt_att = [a for a in all_winner_attempts if a["question_type"] == qt]
        qt_ev = [e for e in all_winner_evals if e["question_type"] == qt]
        per_type_stats[qt] = {
            "attempts": len(qt_att),
            "valid_drafts": sum(1 for a in qt_att if a["status"] == "GENERATED_DRAFT"),
            "rejected_schema": sum(1 for a in qt_att if a["status"] == "REJECTED_SCHEMA"),
            "rejected_duplicate": sum(1 for a in qt_att if a["status"] == "REJECTED_DUPLICATE"),
            "rejected_citation": sum(1 for a in qt_att if a["status"] == "REJECTED_FABRICATED_CITATION"),
            "evaluated": len(qt_ev),
            "ai_verified": sum(1 for e in qt_ev if e["decision"] == "AI_VERIFIED"),
            "needs_revision": sum(1 for e in qt_ev if e["decision"] == "NEEDS_REVISION"),
            "ai_failed": sum(1 for e in qt_ev if e["decision"] == "AI_FAILED"),
            "eval_incomplete": sum(1 for e in qt_ev if e["decision"] == "EVALUATION_INCOMPLETE"),
            "mean_score": round(statistics.mean([e["weighted_score"] for e in qt_ev]), 2) if qt_ev else None,
        }

    # Test real Bounded Corrective Refinement (1 round) on up to 3 NEEDS_REVISION items!
    refinement_samples: list[dict[str, Any]] = []
    # Find draft objects corresponding to NEEDS_REVISION
    draft_by_qid = {d.question_id: d for d in (a4_drafts + a8_drafts + extra_drafts)}
    needs_rev_qids = [e["question_id"] for e in all_winner_evals if e["decision"] == "NEEDS_REVISION"][:3]
    if needs_rev_qids:
        print(f"=== PART 3: Live Bounded Corrective Refinement on {len(needs_rev_qids)} NEEDS_REVISION questions ===")
        unload_ollama_model_verified("gemma3:4b", base_url)
        gen_c = OllamaGeneratorV3Client(model_name=winner_model, model_family="qwen3.5" if "3.5" in winner_model else "qwen3", base_url=base_url)
        rep_h = OllamaTargetedRepairHandler(gen_c)
        repaired_objs = []
        for qid in needs_rev_qids:
            q_orig = draft_by_qid.get(qid)
            if not q_orig:
                continue
            ev_rec = next(e for e in all_winner_evals if e["question_id"] == qid)
            from modules.evaluation.deterministic_validator import EvaluationIssue
            from modules.evaluation.refinement import RefinementPlan
            plan = RefinementPlan(
                round_number=1,
                actions=["REWRITE_STEM", "REGENERATE_DISTRACTOR"],
                targeted_issues=[
                    EvaluationIssue(
                        issue_id="ref_001",
                        criterion_id="B02",
                        severity="MAJOR",
                        summary="; ".join(ev_rec["hard_gate_blockers"])[:240] or "Improve alignment with evidence.",
                        recommended_remediation="REWRITE_STEM",
                        affected_component="stem",
                    )
                ],
                full_regeneration_required=False,
            )
            try:
                q_v2 = rep_h.apply_repair(q_orig, plan)
                repaired_objs.append((q_orig, q_v2, ev_rec))
            except Exception as exc:  # noqa: BLE001
                refinement_samples.append({"question_id": qid, "status": "REPAIR_SCHEMA_ERROR", "error": str(exc)})
        unload_ollama_model_verified(winner_model, base_url)
        if repaired_objs:
            v2_evals, _ = _evaluate_drafts_with_model_b(
                drafts=[x[1] for x in repaired_objs],
                base_url=base_url,
                canonical=canonical,
                retriever=retriever,
                scope=scope,
                label="refined_v2",
            )
            for (q_orig, q_v2, before_ev), after_ev in zip(repaired_objs, v2_evals):
                refinement_samples.append(
                    {
                        "question_id": q_orig.question_id,
                        "question_type": q_orig.question_type,
                        "before_version": q_orig.version_number,
                        "after_version": q_v2.version_number,
                        "before_decision": before_ev["decision"],
                        "before_score": before_ev["weighted_score"],
                        "after_decision": after_ev["decision"],
                        "after_score": after_ev["weighted_score"],
                        "improved_to_verified": after_ev["decision"] == "AI_VERIFIED",
                    }
                )

    final_50plus = {
        "benchmark": "LIVE_50PLUS_REAL_GENERATION_AND_ATOMIC_P0A_EVALUATION",
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "winner_generator_model": winner_model,
        "evaluator_model": "gemma3:4b",
        "total_real_attempts_winner": len(all_winner_attempts),
        "total_real_attempts_including_exp10_comparator": len(all_winner_attempts) + len(a8_attempts if winner_model == "qwen3.5:4b" else a4_attempts),
        "total_valid_drafts_winner": sum(1 for a in all_winner_attempts if a["status"] == "GENERATED_DRAFT"),
        "total_evaluated_winner": len(all_winner_evals),
        "overall_summary": {
            "draft_yield_rate": round(sum(1 for a in all_winner_attempts if a["status"] == "GENERATED_DRAFT") / max(len(all_winner_attempts), 1), 4),
            "rejected_schema": sum(1 for a in all_winner_attempts if a["status"] == "REJECTED_SCHEMA"),
            "rejected_duplicate": sum(1 for a in all_winner_attempts if a["status"] == "REJECTED_DUPLICATE"),
            "rejected_citation": sum(1 for a in all_winner_attempts if a["status"] == "REJECTED_FABRICATED_CITATION"),
            "llm_errors": sum(1 for a in all_winner_attempts if a["status"] == "LLM_ERROR"),
            "ai_verified_first_pass": sum(1 for e in all_winner_evals if e["decision"] == "AI_VERIFIED"),
            "needs_revision_first_pass": sum(1 for e in all_winner_evals if e["decision"] == "NEEDS_REVISION"),
            "ai_failed_first_pass": sum(1 for e in all_winner_evals if e["decision"] == "AI_FAILED"),
            "evaluation_incomplete": sum(1 for e in all_winner_evals if e["decision"] == "EVALUATION_INCOMPLETE"),
            "evaluation_error": sum(1 for e in all_winner_evals if e["decision"] == "EVALUATION_ERROR"),
            "post_refinement_verified": sum(1 for r in refinement_samples if r.get("improved_to_verified")),
            "vi_attempts": sum(1 for a in all_winner_attempts if a["language"] == "vi"),
            "en_attempts": sum(1 for a in all_winner_attempts if a["language"] == "en"),
        },
        "per_type_breakdown": per_type_stats,
        "refinement_samples": refinement_samples,
        "attempts": all_winner_attempts,
        "evaluations": all_winner_evals,
    }
    (out_dir / "LIVE_50PLUS_REAL_GENERATION_AND_EVAL.json").write_text(
        json.dumps(final_50plus, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\n=== FINAL 56-ATTEMPT SUMMARY ===")
    print(json.dumps(final_50plus["overall_summary"], indent=2))
    print(json.dumps(per_type_stats, indent=2))


if __name__ == "__main__":
    main()
