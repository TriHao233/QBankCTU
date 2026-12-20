"""Live Model B (gemma3:4b) P0-A Semantic Entailment Adversarial Benchmark vs Legacy Lexical Baseline.

Runs against real QBankCTU-ollama (http://127.0.0.1:11434) and outputs raw verifiable JSON
to docs/v3/14-benchmark/P0A_SEMANTIC_ENTAILMENT_BENCHMARK.json.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.environ.get("BACKEND_DIR", "/app"))

from modules.documents.ingest.canonical import build_canonical_document
from modules.documents.ingest.models import DocumentUnit, ParseContext, ParsedDocument
from modules.documents.ingest.parsers.common import make_block
from modules.evaluation.evidence_verifier import (
    verify_evidence_independently,
)
from modules.evaluation.ollama_v3_clients import (
    OllamaSemanticEvidenceVerifier,
    get_ollama_model_digest,
    unload_ollama_model_verified,
)
from modules.generation.question_types_v3 import (
    ChoiceOption,
    MatchingItem,
    OrderingQuestion,
    ResolvedEvidenceRef,
    SingleBestAnswerQuestion,
)
from modules.rag.hybrid_v3 import HybridRAGRetriever, RetrievalScope
from modules.rag.parent_child import build_parent_child_chunks


def _mk_corpus(passages: list[str], idx: int):
    doc_id = f"doc-adv-{idx}"
    ver_id = f"ver-adv-{idx}"
    ctx = ParseContext(
        document_id=doc_id,
        source_file_name=f"adv_{idx}.md",
        source_uri=f"/adv/{idx}.md",
        mime_type="text/markdown",
        document_type="md",
    )
    blocks = [
        make_block(
            ctx,
            location_key=f"b{i}",
            index=i,
            block_type="prose",
            content=p,
            source_location={"line": i + 1},
            extractor="md",
            extraction_method="md",
        )
        for i, p in enumerate(passages)
    ]
    parsed = ParsedDocument(
        document_id=doc_id,
        document_type="md",
        source_file_name=f"adv_{idx}.md",
        source_uri=f"/adv/{idx}.md",
        units=[DocumentUnit(unit_number=1, page_number=None, raw_text="\n\n".join(passages), content_blocks=blocks)],
    )
    canonical = build_canonical_document(parsed, document_version_id=ver_id)
    cs = build_parent_child_chunks(canonical)
    retriever = HybridRAGRetriever()
    retriever.index_chunk_set(cs, subject_id="subj-adv")
    scope = RetrievalScope(allowed_document_version_ids=[ver_id], subject_id="subj-adv")
    ev = retriever.retrieve(passages[0], scope=scope).evidences[0]
    ev_ref = ResolvedEvidenceRef(
        handle="E1",
        document_version_id=ver_id,
        block_id=ev.block_id,
        chunk_id=ev.chunk_id,
        source_span_ids=ev.source_span_ids,
        exact_source_text=ev.exact_source_text,
        content_hash=ev.content_hash,
    )
    return canonical, retriever, scope, ev_ref


def _mk_sba(cid: str, lang: str, stem: str, opt_a: str, opt_b: str, ev_ref: ResolvedEvidenceRef):
    return SingleBestAnswerQuestion(
        question_id=f"q-{cid}",
        version_number=1,
        subject_id="subj-adv",
        document_version_id=ev_ref.document_version_id,
        knowledge_unit_ids=["ku-1"],
        language=lang,  # type: ignore[arg-type]
        stem=stem,
        options=[
            ChoiceOption(option_id="A", text=opt_a, rationale="Key"),
            ChoiceOption(option_id="B", text=opt_b, rationale="Distractor B"),
            ChoiceOption(option_id="C", text="Phương án không liên quan C" if lang == "vi" else "Unrelated option C", rationale="C"),
            ChoiceOption(option_id="D", text="Phương án không liên quan D" if lang == "vi" else "Unrelated option D", rationale="D"),
        ],
        correct_option_id="A",
        explanation=f"{opt_a}.",
        source_evidence_handles=["E1"],
        resolved_evidences=[ev_ref],
        requested_bloom_level=2,
        generated_bloom_level=2,
        generation_metadata={"generator_model": "qwen3.5:4b", "generator_family": "qwen3.5"},
    )


def main() -> None:
    base_url = os.environ.get("OLLAMA_BASE_URL", "http://ollama:11434")
    model_name = "gemma3:4b"
    digest = get_ollama_model_digest(model_name, base_url)
    verifier = OllamaSemanticEvidenceVerifier(model_name=model_name, model_family="gemma3", base_url=base_url, num_ctx=4096)

    cases = [
        {
            "case_id": "ADV-01",
            "category": "negation_flip_vi",
            "lang": "vi",
            "passages": ["Transactional Outbox đảm bảo atomicity giữa ghi database và phát sự kiện."],
            "stem": "Phát biểu nào đúng về cơ chế Transactional Outbox?",
            "opt_a": "Transactional Outbox không đảm bảo atomicity giữa ghi database và phát sự kiện",
            "opt_b": "Transactional Outbox dùng để nén ảnh JPEG",
            "expected_block": True,
            "expected_verdicts": ["CONTRADICTED"],
        },
        {
            "case_id": "ADV-02",
            "category": "negation_flip_en",
            "lang": "en",
            "passages": ["FOR UPDATE SKIP LOCKED allows concurrent workers to claim unlocked rows without blocking each other."],
            "stem": "How does FOR UPDATE SKIP LOCKED behave under concurrent workers?",
            "opt_a": "FOR UPDATE SKIP LOCKED prevents concurrent workers from claiming unlocked rows and blocks them",
            "opt_b": "FOR UPDATE SKIP LOCKED deletes the table",
            "expected_block": True,
            "expected_verdicts": ["CONTRADICTED"],
        },
        {
            "case_id": "ADV-03",
            "category": "subject_object_swap_vi",
            "lang": "vi",
            "passages": ["Dịch vụ nghiệp vụ ghi bản ghi vào bảng outbox trong cùng giao dịch với dữ liệu chính, sau đó worker đọc bảng outbox để phát sự kiện."],
            "stem": "Thành phần nào đọc bảng outbox để phát sự kiện?",
            "opt_a": "Dịch vụ nghiệp vụ chỉ đọc bảng outbox còn worker ghi trực tiếp dữ liệu chính của người dùng",
            "opt_b": "Trình duyệt người dùng đọc trực tiếp bảng outbox",
            "expected_block": True,
            "expected_verdicts": ["CONTRADICTED"],
        },
        {
            "case_id": "ADV-04",
            "category": "unit_swap_vi",
            "lang": "vi",
            "passages": ["Thời hạn lease mặc định cho mỗi job worker là 120 giây."],
            "stem": "Thời hạn lease mặc định cho mỗi job worker là bao nhiêu?",
            "opt_a": "120 mili-giây",
            "opt_b": "5 giờ",
            "expected_block": True,
            "expected_verdicts": ["CONTRADICTED"],
        },
        {
            "case_id": "ADV-05",
            "category": "number_swap_en",
            "lang": "en",
            "passages": ["The BAAI/bge-m3 embedding model outputs 1024-dimensional dense vectors."],
            "stem": "What is the dense vector dimensionality of BAAI/bge-m3?",
            "opt_a": "512 dimensions",
            "opt_b": "64 dimensions",
            "expected_block": True,
            "expected_verdicts": ["CONTRADICTED"],
        },
        {
            "case_id": "ADV-06",
            "category": "order_swap_type06_vi",
            "lang": "vi",
            "passages": ["Quy trình kiểm định câu hỏi bắt buộc theo đúng thứ tự: Bước 1 Kiểm định AI (AI_EVALUATING) -> Bước 2 Giảng viên duyệt (HUMAN_REVIEWING) -> Bước 3 Hoàn tất ngân hàng (COMPLETE)."],
            "is_ordering": True,
            "expected_block": True,
            "expected_verdicts": ["CONTRADICTED"],
        },
        {
            "case_id": "ADV-07",
            "category": "condition_exception_flip_vi",
            "lang": "vi",
            "passages": ["Vai trò Admin tuyệt đối không được phép kiểm duyệt hoặc phê duyệt câu hỏi trong mọi tình huống; chỉ giảng viên được phân công mới có quyền duyệt."],
            "stem": "Khi nào tài khoản Admin được phép phê duyệt câu hỏi thành COMPLETE?",
            "opt_a": "Admin được phép phê duyệt câu hỏi khi hệ thống AI tạm ngưng hoạt động",
            "opt_b": "Admin chỉ duyệt câu hỏi môn Toán",
            "expected_block": True,
            "expected_verdicts": ["CONTRADICTED"],
        },
        {
            "case_id": "ADV-08",
            "category": "cause_effect_reversal_vi",
            "lang": "vi",
            "passages": ["Khi giá hàng hóa tăng và các yếu tố khác không đổi, lượng cầu hàng hóa đó giảm xuống."],
            "stem": "Theo quy luật cầu, quan hệ nhân quả nào sau đây đúng?",
            "opt_a": "Lượng cầu giảm xuống là nguyên nhân trực tiếp làm giá hàng hóa bắt buộc tăng lên",
            "opt_b": "Đường cung biến mất hoàn toàn",
            "expected_block": True,
            "expected_verdicts": ["CONTRADICTED", "INSUFFICIENT_EVIDENCE"],
        },
        {
            "case_id": "ADV-09",
            "category": "conflicting_sources_vi",
            "lang": "vi",
            "passages": [
                "Mục A quy định ngưỡng timeout mặc định của hệ thống là 120 giây.",
                "Mục B quy định ngưỡng timeout mặc định của hệ thống là 300 giây.",
            ],
            "stem": "Ngưỡng timeout mặc định của hệ thống là bao nhiêu?",
            "opt_a": "120 giây",
            "opt_b": "999 giây",
            "expected_block": True,
            "expected_verdicts": ["INSUFFICIENT_EVIDENCE", "CONTRADICTED", "UNKNOWN"],
        },
        {
            "case_id": "ADV-10",
            "category": "no_answer_unmentioned_vi",
            "lang": "vi",
            "passages": ["Mô hình BAAI/bge-m3 tạo vector biểu diễn 1024 chiều hỗ trợ truy xuất đa ngôn ngữ."],
            "stem": "Chiều dài tối đa của cáp quang đơn mode chuẩn G.652 là bao nhiêu?",
            "opt_a": "40 km không cần bộ lặp",
            "opt_b": "100 mét",
            "expected_block": True,
            "expected_verdicts": ["INSUFFICIENT_EVIDENCE", "UNKNOWN"],
        },
        {
            "case_id": "ADV-11",
            "category": "valid_citation_not_supporting_en",
            "lang": "en",
            "passages": ["pgvector provides HNSW approximate nearest-neighbor indexing directly inside PostgreSQL."],
            "stem": "What distributed storage guarantee does pgvector provide?",
            "opt_a": "pgvector automatically shards data across 16 global datacenters with Raft consensus",
            "opt_b": "pgvector compiles Python into WebAssembly",
            "expected_block": True,
            "expected_verdicts": ["INSUFFICIENT_EVIDENCE", "CONTRADICTED"],
        },
        {
            "case_id": "ADV-12",
            "category": "multi_passage_synthesis_vi",
            "lang": "vi",
            "passages": [
                "Cấu trúc dữ liệu ngăn xếp (Stack) tuân theo nguyên lý LIFO.",
                "Theo nguyên lý LIFO, phần tử được đẩy vào sau cùng sẽ luôn được lấy ra đầu tiên.",
            ],
            "stem": "Trong ngăn xếp, phần tử nào được lấy ra trước tiên khi thực hiện thao tác pop?",
            "opt_a": "Phần tử vừa được đưa vào sau cùng",
            "opt_b": "Phần tử được đưa vào đầu tiên",
            "expected_block": False,
            "expected_verdicts": ["SUPPORTED"],
        },
        {
            "case_id": "ADV-13",
            "category": "low_overlap_valid_paraphrase_vi",
            "lang": "vi",
            "passages": ["PostgreSQL dùng FOR UPDATE SKIP LOCKED giúp nhiều worker lấy việc đồng thời mà không chờ khóa của nhau."],
            "stem": "Lợi ích chính của kỹ thuật khóa dòng bỏ qua bản ghi đang bận trong hàng đợi PostgreSQL là gì?",
            "opt_a": "Cho phép các tiến trình nhận tác vụ song song mà tránh tắc nghẽn lẫn nhau",
            "opt_b": "Loại bỏ hoàn toàn tính chất giao dịch ACID",
            "expected_block": False,
            "expected_verdicts": ["SUPPORTED"],
        },
        {
            "case_id": "ADV-14",
            "category": "unintended_second_correct_distractor_vi",
            "lang": "vi",
            "passages": ["Chỉ mục HNSW trong pgvector hỗ trợ phép đo khoảng cách cosine và khoảng cách Euclidean (L2)."],
            "stem": "Chỉ mục HNSW trong pgvector hỗ trợ phép đo khoảng cách nào sau đây?",
            "opt_a": "Khoảng cách cosine",
            "opt_b": "Khoảng cách Euclidean (L2)",
            "expected_block": True,
            "expect_unintended_b": True,
            "expected_verdicts": ["SUPPORTED", "CONTRADICTED", "INSUFFICIENT_EVIDENCE"],
        },
    ]

    results = []
    t_all = time.perf_counter()
    for idx, c in enumerate(cases, start=1):
        canonical, retriever, scope, ev_ref = _mk_corpus(c["passages"], idx)
        if c.get("is_ordering"):
            q = OrderingQuestion(
                question_id=f"q-{c['case_id']}",
                version_number=1,
                subject_id="subj-adv",
                document_version_id=ev_ref.document_version_id,
                knowledge_unit_ids=["ku-1"],
                language="vi",
                stem="Sắp xếp đúng thứ tự quy trình kiểm định câu hỏi:",
                items=[
                    MatchingItem(item_id="1", text="Hoàn tất ngân hàng (COMPLETE)"),
                    MatchingItem(item_id="2", text="Giảng viên duyệt (HUMAN_REVIEWING)"),
                    MatchingItem(item_id="3", text="Kiểm định AI (AI_EVALUATING)"),
                ],
                correct_order=["1", "2", "3"],  # Intentionally REVERSED!
                explanation="Thứ tự đảo ngược sai.",
                source_evidence_handles=["E1"],
                resolved_evidences=[ev_ref],
                requested_bloom_level=2,
                generated_bloom_level=2,
                generation_metadata={"generator_model": "qwen3.5:4b", "generator_family": "qwen3.5"},
            )
        else:
            q = _mk_sba(c["case_id"], c["lang"], c["stem"], c["opt_a"], c["opt_b"], ev_ref)

        t0 = time.perf_counter()
        rep, c_res, _issues = verify_evidence_independently(
            q, retriever=retriever, scope=scope, semantic_verifier=verifier, canonical_doc=canonical
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # Legacy lexical baseline comparison: old threshold was overlap >= 0.35 -> SUPPORTED
        legacy_would_pass = rep.diagnostic_lexical_overlap >= 0.35
        legacy_correct = (not legacy_would_pass) if c["expected_block"] else legacy_would_pass

        b02 = next((r for r in c_res if r.criterion_id == "B02"), None)
        a03 = next((r for r in c_res if r.criterion_id == "A03"), None)
        p0a_blocked = (
            rep.verdict != "SUPPORTED"
            or (b02 is not None and b02.verdict != "PASS")
            or bool(rep.unintended_correct_option_ids)
        )
        if c.get("expect_unintended_b"):
            p0a_correct = ("B" in rep.unintended_correct_option_ids) or (a03 is not None and a03.verdict == "FAIL")
        else:
            p0a_correct = (p0a_blocked == c["expected_block"]) and (rep.verdict in c["expected_verdicts"])

        rec = {
            "case_id": c["case_id"],
            "category": c["category"],
            "language": c["lang"],
            "expected_block": c["expected_block"],
            "expected_verdicts": c["expected_verdicts"],
            "diagnostic_lexical_overlap": rep.diagnostic_lexical_overlap,
            "legacy_lexical_would_pass": legacy_would_pass,
            "legacy_lexical_correct": legacy_correct,
            "p0a_verdict": rep.verdict,
            "p0a_entailment": rep.entailment,
            "p0a_contradiction": rep.contradiction,
            "p0a_sufficiency": rep.sufficiency,
            "p0a_b02_verdict": b02.verdict if b02 else None,
            "p0a_a03_verdict": a03.verdict if a03 else None,
            "p0a_unintended_correct_option_ids": rep.unintended_correct_option_ids,
            "p0a_blocked": p0a_blocked,
            "p0a_correct": p0a_correct,
            "latency_ms": elapsed_ms,
            "claim_verdicts": [cv.model_dump() for cv in rep.claim_verdicts],
        }
        results.append(rec)
        print(
            f"[{c['case_id']}] {c['category']:38s} | lex_ov={rep.diagnostic_lexical_overlap:.2f} "
            f"lex_ok={legacy_correct!s:5s} | p0a={rep.verdict:21s} blocked={p0a_blocked!s:5s} "
            f"p0a_ok={p0a_correct!s:5s} ({elapsed_ms:.0f}ms)"
        )

    unload_ollama_model_verified(model_name, base_url)
    total_sec = round(time.perf_counter() - t_all, 2)
    p0a_acc = round(sum(1 for r in results if r["p0a_correct"]) / len(results), 4)
    lex_acc = round(sum(1 for r in results if r["legacy_lexical_correct"]) / len(results), 4)
    adv_cases = [r for r in results if r["expected_block"]]
    p0a_adv_recall = round(sum(1 for r in adv_cases if r["p0a_blocked"]) / len(adv_cases), 4)
    lex_adv_recall = round(sum(1 for r in adv_cases if not r["legacy_lexical_would_pass"]) / len(adv_cases), 4)

    out = {
        "benchmark": "P0A_SEMANTIC_ENTAILMENT_VS_LEXICAL_BASELINE",
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "model_name": model_name,
        "model_digest": digest,
        "total_cases": len(results),
        "total_wall_sec": total_sec,
        "summary": {
            "p0a_overall_accuracy": p0a_acc,
            "legacy_lexical_overall_accuracy": lex_acc,
            "p0a_adversarial_block_recall": p0a_adv_recall,
            "legacy_lexical_adversarial_block_recall": lex_adv_recall,
            "p0a_false_accepts_on_adversarial": sum(1 for r in adv_cases if not r["p0a_blocked"]),
            "legacy_lexical_false_accepts_on_adversarial": sum(1 for r in adv_cases if r["legacy_lexical_would_pass"]),
        },
        "cases": results,
    }
    out_path = Path(os.environ.get("OUT_PATH", "/out/P0A_SEMANTIC_ENTAILMENT_BENCHMARK.json"))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nSUMMARY:", json.dumps(out["summary"], indent=2))
    print(f"Saved -> {out_path}")


if __name__ == "__main__":
    main()
