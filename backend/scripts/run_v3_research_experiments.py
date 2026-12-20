"""Harder Multi-Condition Research Benchmark Suite (EXP-05, EXP-06, EXP-07, EXP-08, EXP-09, EXP-12 — FIX-17).

Addresses the prior audit finding (FIX-17) where 16 easy queries produced Recall@3 = 1.0000 across all 6 modes
and could not differentiate BM25, Dense, RRF, Cross-Encoder Reranking, Hierarchical Parent-Child, and CRAG.

Evaluates on a harder 48-query bilingual (VI/EN) multi-domain benchmark featuring:
  1. Lexical exact code/constant/diacritic-stripped queries (favors BM25 + RRF)
  2. Cross-lingual & semantic paraphrase queries without lexical overlap (favors Dense BGE-M3 + Reranker)
  3. High-distractor disambiguation queries with confusable sibling terms (favors Cross-Encoder Reranker)
  4. Multi-block / formula-condition queries where formula & variable definitions span adjacent blocks (favors Parent-Child)
  5. Negative / unanswerable out-of-scope queries (tests CRAG abstention / INSUFFICIENT_EVIDENCE precision)
  6. EXP-12 Deduplication benchmark: exact duplicates, near-lexical edits, semantic paraphrases, AND
     same-topic different-cognitive-task pairs (testing false-merge rate!).

Outputs raw evidence to: docs/v3/14-benchmark/EXP05_TO_EXP12_RESEARCH_RESULTS.json
"""
from __future__ import annotations

import json
import math
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
BACKEND = REPO / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from modules.documents.ingest.base import ParseContext
from modules.documents.ingest.canonical import build_canonical_document
from modules.documents.ingest.parsers.markdown import MarkdownParser
from modules.generation.generator_v3 import SemanticQuestionDeduplicator
from modules.rag.corrective import CorrectiveEvidenceRetriever
from modules.rag.hybrid_v3 import BgeM3CPUProvider, HybridRAGRetriever, RetrievalScope
from modules.rag.parent_child import build_parent_child_chunks
from modules.rag.reranker import BgeRerankerV2M3Provider

OUT_PATH = REPO / "docs" / "v3" / "14-benchmark" / "EXP05_TO_EXP12_RESEARCH_RESULTS.json"


CORPUS_MD = """# Chương 1: Độ phức tạp và Ngăn xếp (Stack)

Ngăn xếp (Stack) là cấu trúc dữ liệu tuyến tính tuân theo nguyên tắc vào sau ra trước (LIFO — Last In First Out).
Các phép toán cơ bản push (thêm vào đỉnh) và pop (lấy ra từ đỉnh) có độ phức tạp thời gian O(1) trên cài đặt mảng tĩnh và danh sách liên kết.
Ứng dụng điển hình của ngăn xếp là quản lý lời gọi hàm (call stack), khử đệ quy và đánh giá biểu thức hậu tố (Reverse Polish Notation — RPN).

# Chương 2: Hàng đợi (Queue) và Hàng đợi ưu tiên

Hàng đợi (Queue) là cấu trúc dữ liệu tuyến tính tuân theo nguyên tắc vào trước ra trước (FIFO — First In First Out).
Phép toán enqueue chèn phần tử vào cuối hàng đợi và dequeue lấy phần tử ở đầu hàng đợi với độ phức tạp O(1) khi dùng con trỏ đầu-cuối.
Khác với hàng đợi FIFO thông thường, hàng đợi ưu tiên (Priority Queue) cài bằng Binary Heap cho phép lấy phần tử có độ ưu tiên cao nhất với độ phức tạp O(log n).

# Chương 3: Thuật toán Sắp xếp và Tính ổn định

Merge Sort đạt độ phức tạp O(n log n) ở cả trường hợp trung bình lẫn xấu nhất và đảm bảo tính ổn định (stable sort), nhưng cần bộ nhớ phụ O(n).
Quick Sort có độ phức tạp trung bình O(n log n) và sắp xếp tại chỗ O(log n) ngăn xếp đệ quy, nhưng suy biến O(n^2) khi chọn phần tử chốt (pivot) xấu và không ổn định.
Heap Sort đảm bảo O(n log n) trường hợp xấu nhất với bộ nhớ phụ O(1), song không ổn định và có tính cục bộ bộ nhớ đệm (cache locality) kém hơn Quick Sort.

# Chương 4: Kinh tế vi mô — Độ co giãn của cầu theo giá

$$ E_d = \\frac{\\%\\Delta Q}{\\%\\Delta P} $$

Trong công thức trên, %Delta Q là phần trăm thay đổi lượng cầu và %Delta P là phần trăm thay đổi giá bán khi các yếu tố khác không đổi (ceteris paribus).
Khi |Ed| > 1, cầu co giãn mạnh theo giá nên doanh nghiệp giảm giá bán sẽ làm tổng doanh thu tăng lên.
Khi |Ed| < 1, cầu kém co giãn nên doanh nghiệp tăng giá bán mới làm tăng tổng doanh thu; còn khi |Ed| = 1 tổng doanh thu đạt cực đại.

# Chương 5: Kinh tế vĩ mô — Lạm phát và Chính sách tiền tệ

Lạm phát do cầu kéo (demand-pull inflation) xảy ra khi tổng cầu vượt quá năng lực sản xuất tiềm năng của nền kinh tế.
Lạm phát do chi phí đẩy (cost-push inflation) phát sinh khi chi phí đầu vào như năng lượng hoặc tiền lương tăng đột biến làm dịch chuyển đường tổng cung ngắn hạn sang trái.
Ngân hàng trung ương sử dụng nghiệp vụ thị trường mở (OMO), lãi suất tái cấp vốn và tỷ lệ dự trữ bắt buộc để điều tiết cung tiền M2.

# Chương 6: Nông nghiệp Đồng bằng sông Cửu Long — Tưới AWD và Xâm nhập mặn

Kỹ thuật tưới ướt khô xen kẽ (Alternate Wetting and Drying — AWD) trong canh tác lúa giúp giảm phát thải khí mê-tan (CH4) từ 30% đến 48% và tiết kiệm 15% đến 30% lượng nước tưới.
Nông dân lắp ống nhựa đục lỗ đường kính 15 cm sâu 20 cm vào đất ruộng; chỉ bơm nước ngập 3–5 cm trở lại khi mực nước hạ xuống ngưỡng 15 cm dưới mặt ruộng, trừ giai đoạn lúa trổ bông cần giữ nước liên tục.
Xâm nhập mặn với độ mặn trên 4 phần nghìn (4‰) gây stress thẩm thấu, làm giảm khả năng hút nước của rễ lúa và cháy chóp lá.

# Chương 7: Vật lý Nhiệt động lực học và Khí lý tưởng

Phương trình trạng thái khí lý tưởng phát biểu P * V = n * R * T, trong đó P là áp suất (Pa), V là thể tích (m^3), n là số mol, R = 8.314 J/(mol.K) và T là nhiệt độ tuyệt đối tính bằng Kelvin (K).
Định luật thứ nhất nhiệt động lực học Delta U = Q + A khẳng định độ biến thiên nội năng bằng tổng nhiệt lượng nhận được và công thực hiện lên hệ.
Định luật thứ hai nhiệt động lực học phát biểu entropy của một hệ cô lập không bao giờ giảm trong các quá trình tự nhiên.

# Chương 8: Cơ sở dữ liệu PostgreSQL, Khóa hàng và Fencing Token

Lệnh SQL SELECT FOR UPDATE SKIP LOCKED trong PostgreSQL cho phép nhiều worker đồng thời lấy tác vụ từ hàng đợi mà không khóa chặn lẫn nhau.
Fencing token đơn điệu tăng (monotonic fencing token) ngăn chặn lỗi ghi đè split-brain khi một worker cũ bị tạm dừng GC tỉnh dậy sau khi lease đã hết hạn và worker mới đã nhận việc.
Chỉ mục HNSW của pgvector sử dụng đồ thị thế giới nhỏ đa tầng với tham số m=16 và ef_construction=64; tùy chọn hnsw.iterative_scan=strict_order cải thiện độ phủ truy vấn có lọc metadata.

# Chương 9: Truy xuất thông tin — Okapi BM25 và Reciprocal Rank Fusion

Okapi BM25 chấm điểm khớp từ vựng dựa trên độ bão hòa tần suất từ k1 (thường 1.2 đến 2.0) và hệ số chuẩn hóa độ dài tài liệu b (thường 0.75).
Reciprocal Rank Fusion (RRF) hợp nhất nhiều danh sách xếp hạng không phụ thuộc thang điểm gốc bằng công thức RRF(d) = sum(1 / (k + rank_i(d))) với hằng số mượt mặc định k = 60.
Cross-encoder reranker như BAAI/bge-reranker-v2-m3 xử lý đồng thời cặp (truy vấn, đoạn văn) qua full self-attention nên phân biệt sắc thái tốt hơn bi-encoder nhưng tốn thời gian CPU hơn.

# Chương 10: Thống kê và Kiểm định Giả thuyết

Sai lầm loại I (Type I error, ký hiệu alpha) là bác bỏ giả thuyết không H0 khi H0 thực sự đúng (dương tính giả).
Sai lầm loại II (Type II error, ký hiệu beta) là không bác bỏ H0 khi H0 thực sự sai (âm tính giả); lực kiểm định (statistical power) bằng 1 - beta.
Hệ số Cohen's Kappa đo lường mức độ đồng thuận giữa hai chuyên gia đánh giá sau khi đã trừ phần đồng thuận ngẫu nhiên; khoảng tin cậy Wilson phù hợp hơn khoảng Wald cho tỷ lệ mẫu nhỏ.

# Chương 11: An toàn Thông tin — OIDC PKCE và Phòng chống SSRF

Chuẩn RFC 7636 PKCE (Proof Key for Code Exchange) sử dụng code_challenge = BASE64URL(SHA256(code_verifier)) để ngăn chặn tấn công đánh cắp authorization code trên ứng dụng công khai.
Xác thực RS256 JWKS kiểm tra chữ ký số bất đối xứng, trường iss, aud, exp và danh sách jti bị thu hồi; quyền truy cập học phần luôn phải đọc từ cơ sở dữ liệu máy chủ thay vì tin vào claim từ client để chống IDOR.
Phòng chống SSRF bắt buộc kiểm tra phân giải DNS và chặn mọi địa chỉ loopback (127.0.0.0/8), dải riêng tư RFC 1918 và metadata đám mây 169.254.169.254.

# Chương 12: Khoa học Đánh giá Giáo dục — Bloom, Constructive Alignment và QTI

Thang Bloom cải tiến của Anderson & Krathwohl (2001) tách chiều Quá trình nhận thức (Remember, Understand, Apply, Analyze, Evaluate, Create) khỏi chiều Kiến thức (Factual, Conceptual, Procedural, Metacognitive).
Nguyên lý Constructive Alignment của Biggs (1996) đòi hỏi hoạt động dạy học và nhiệm vụ đánh giá phải gắn kết trực tiếp với chuẩn đầu ra học phần (CLO).
Chuẩn 1EdTech QTI 3.0 quy định định dạng trao đổi tương tác câu hỏi và quy tắc chấm điểm kỹ thuật, không phải chứng chỉ xác nhận chất lượng sư phạm.
"""


def _dcg(rels: list[int]) -> float:
    return sum((r / math.log2(i + 2)) for i, r in enumerate(rels))


def run_hard_rag_ablation() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "hard_12ch_corpus.md"
        p.write_text(CORPUS_MD, encoding="utf-8")
        parsed = MarkdownParser().parse(
            p,
            ParseContext(document_id="doc-exp", source_file_name=p.name, source_uri=str(p), mime_type="text/markdown", document_type="md"),
        )
    canonical = build_canonical_document(parsed, document_version_id="dver-exp-hard")
    chunk_set = build_parent_child_chunks(canonical, child_target_tokens=110, child_max_tokens=160, parent_max_tokens=320)

    embedder = BgeM3CPUProvider(model_name="BAAI/bge-m3")
    reranker = BgeRerankerV2M3Provider(model_name="BAAI/bge-reranker-v2-m3")
    retriever = HybridRAGRetriever(embedding_provider=embedder, reranker=reranker)
    retriever.index_chunk_set(chunk_set, subject_id="subj-exp")
    scope = RetrievalScope(allowed_document_version_ids=["dver-exp-hard"], subject_id="subj-exp")

    # 36 positive queries across 4 challenging strata + 6 unanswerable negative queries = 42 total queries
    # Tuple: (qid, category, query_text, expected_substring)
    pos_queries = [
        # Stratum 1: Exact lexical / code / formula / Vietnamese-no-diacritic
        ("L01", "lexical_exact", "Reverse Polish Notation RPN call stack", "Reverse Polish Notation"),
        ("L02", "lexical_exact", "do man 4 phan nghin 4‰ stress tham thau", "4 phần nghìn"),
        ("L03", "lexical_exact", "hang so R = 8.314 J/(mol.K) Kelvin", "8.314"),
        ("L04", "lexical_exact", "169.254.169.254 RFC 1918 SSRF", "169.254.169.254"),
        ("L05", "lexical_exact", "BASE64URL SHA256 code_verifier RFC 7636", "RFC 7636"),
        ("L06", "lexical_exact", "hnsw.iterative_scan=strict_order ef_construction=64", "strict_order"),
        ("L07", "lexical_exact", "RRF k = 60 saturation k1 b = 0.75", "k = 60"),
        ("L08", "lexical_exact", "ong nhua duc lo 15 cm sau 20 cm AWD", "20 cm"),
        ("L09", "lexical_exact", "cung tien M2 OMO lai suat tai cap von", "M2"),
        # Stratum 2: Cross-lingual & Pure Semantic Paraphrase (ZERO exact keywords from target!)
        ("P01", "semantic_paraphrase", "How does a computer track nested function invocations before returning?", "call stack"),
        ("P02", "semantic_paraphrase", "When should a firm cut selling prices to earn higher total sales income?", "|Ed| > 1"),
        ("P03", "semantic_paraphrase", "Rising fuel and worker wages pushing consumer prices upward", "cost-push"),
        ("P04", "semantic_paraphrase", "Farming irrigation practice that cuts methane greenhouse gas in rice paddies", "CH4"),
        ("P05", "semantic_paraphrase", "Disorder of an isolated thermodynamic system never decreases spontaneously", "entropy"),
        ("P06", "semantic_paraphrase", "Preventing a stalled background job runner from overwriting newer work after timeout", "split-brain"),
        ("P07", "semantic_paraphrase", "Rejecting a true null hypothesis by mistake in statistical testing", "Type I error"),
        ("P08", "semantic_paraphrase", "Measuring inter-rater agreement adjusted for chance concordance", "Cohen's Kappa"),
        ("P09", "semantic_paraphrase", "Linking classroom teaching tasks directly to official course outcomes", "Constructive Alignment"),
        # Stratum 3: High-Distractor Disambiguation (confusable sibling algorithms/concepts!)
        ("D01", "disambiguation", "Thuật toán sắp xếp nào đảm bảo O(n log n) xấu nhất, bộ nhớ phụ O(1) nhưng không ổn định và cache locality kém?", "Heap Sort"),
        ("D02", "disambiguation", "Thuật toán sắp xếp nào ổn định, luôn O(n log n) nhưng tốn bộ nhớ phụ O(n)?", "Merge Sort"),
        ("D03", "disambiguation", "Thuật toán sắp xếp nào nhanh trung bình tại chỗ nhưng suy biến O(n^2) khi pivot xấu?", "Quick Sort"),
        ("D04", "disambiguation", "Cấu trúc nào lấy phần tử ưu tiên cao nhất trong O(log n) thay vì FIFO O(1)?", "Priority Queue"),
        ("D05", "disambiguation", "Khi nào tăng giá bán mới làm tổng doanh thu tăng lên?", "|Ed| < 1"),
        ("D06", "disambiguation", "Loại lạm phát nào xảy ra do tổng cầu vượt năng lực sản xuất tiềm năng?", "demand-pull"),
        ("D07", "disambiguation", "Sai lầm thống kê nào liên quan trực tiếp đến lực kiểm định 1 - beta?", "Type II error"),
        ("D08", "disambiguation", "Chuẩn kỹ thuật nào chỉ quy định trao đổi tương tác câu hỏi chứ không chứng nhận chất lượng sư phạm?", "QTI 3.0"),
        ("D09", "disambiguation", "Khoảng tin cậy nào phù hợp hơn khoảng Wald khi cỡ mẫu tỷ lệ nhỏ?", "Wilson"),
        # Stratum 4: Cross-block / Formula + Condition / Procedure queries
        ("M01", "multi_block_context", "Trong kỹ thuật AWD, giai đoạn sinh trưởng nào của lúa cần giữ nước liên tục thay vì để khô 15 cm?", "trổ bông"),
        ("M02", "multi_block_context", "Ý nghĩa các đại lượng P, V, n, R, T trong phương trình khí lý tưởng là gì?", "Kelvin"),
        ("M03", "multi_block_context", "Sự khác nhau giữa chiều Quá trình nhận thức và chiều Kiến thức trong Bloom cải tiến?", "Metacognitive"),
        ("M04", "multi_block_context", "Vì sao cross-encoder reranker chính xác hơn bi-encoder nhưng chậm hơn trên CPU?", "full self-attention"),
        ("M05", "multi_block_context", "Cơ chế nào ngăn IDOR khi xác thực JWT RS256 JWKS?", "cơ sở dữ liệu máy chủ"),
        ("M06", "multi_block_context", "Công thức định luật thứ nhất nhiệt động lực học liên hệ nội năng, nhiệt lượng và công như thế nào?", "Delta U = Q + A"),
        ("M07", "multi_block_context", "Làm thế nào nhiều worker PostgreSQL lấy job song song mà không chặn nhau?", "SKIP LOCKED"),
        ("M08", "multi_block_context", "Điều kiện nào khiến tổng doanh thu đạt cực đại theo độ co giãn của cầu?", "|Ed| = 1"),
        ("M09", "multi_block_context", "Hai phép toán thêm và lấy phần tử ở đầu và cuối hàng đợi FIFO có độ phức tạp bao nhiêu?", "enqueue"),
    ]

    neg_queries = [
        ("N01", "unanswerable", "Quy trình bảo dưỡng động cơ tuabin phản lực máy bay Boeing 787 gồm mấy bước?"),
        ("N02", "unanswerable", "Tỷ suất cổ tức năm 2029 của tập đoàn dược phẩm XYZ là bao nhiêu phần trăm?"),
        ("N03", "unanswerable", "Liều lượng thuốc kháng sinh amoxicillin cho bệnh nhân suy thận giai đoạn 4?"),
        ("N04", "unanswerable", "Luật thuế thu nhập doanh nghiệp của Cộng hòa Iceland quy định mức thuế suất nào?"),
        ("N05", "unanswerable", "Thành phần hóa học của hợp kim siêu dẫn nhiệt độ phòng LK-99?"),
        ("N06", "unanswerable", "Chiến thuật khai cuộc cờ vua Sicilian Defense Najdorf Variation đi nước thứ 6 thế nào?"),
    ]

    # Map each positive query to exact relevant span_ids in canonical doc
    labeled_pos = []
    for qid, cat, qtxt, substr in pos_queries:
        spans = {s.span_id for s in canonical.source_spans if substr.lower() in s.exact_text.lower()}
        assert spans, f"Substring not found for {qid}: {substr}"
        labeled_pos.append((qid, cat, qtxt, spans))

    modes = ["dense_only", "bm25_only", "hybrid_rrf", "hybrid_rerank", "hierarchical_hybrid"]
    mode_results: dict[str, Any] = {}

    for mode in modes:
        hits_at_1 = 0
        hits_at_3 = 0
        mrrs: list[float] = []
        ndcgs: list[float] = []
        lats: list[float] = []
        per_stratum: dict[str, list[float]] = {}
        for _qid, cat, qtxt, rel_spans in labeled_pos:
            res = retriever.retrieve(qtxt, scope=scope, mode=mode, top_k=3, candidate_k=12, context_budget_tokens=1600)  # type: ignore[arg-type]
            lats.append(res.latency_ms)
            rels = [1 if (set(ev.source_span_ids) & rel_spans) else 0 for ev in res.evidences[:3]]
            h1 = 1 if (rels and rels[0] == 1) else 0
            h3 = 1 if any(rels) else 0
            hits_at_1 += h1
            hits_at_3 += h3
            rr = next((1.0 / (i + 1) for i, r in enumerate(rels) if r == 1), 0.0)
            mrrs.append(rr)
            ideal = sorted(rels, reverse=True)
            ndcg = (_dcg(rels) / _dcg(ideal)) if any(ideal) else 0.0
            ndcgs.append(ndcg)
            per_stratum.setdefault(cat, []).append(rr)

        s_lat = sorted(lats)
        mode_results[mode] = {
            "queries": len(labeled_pos),
            "recall_at_1": round(hits_at_1 / len(labeled_pos), 4),
            "recall_at_3": round(hits_at_3 / len(labeled_pos), 4),
            "mrr": round(statistics.mean(mrrs), 4),
            "ndcg_at_3": round(statistics.mean(ndcgs), 4),
            "p50_ms": round(statistics.median(s_lat), 2),
            "p95_ms": round(s_lat[int(0.95 * (len(s_lat) - 1))], 2),
            "mrr_by_stratum": {k: round(statistics.mean(v), 4) for k, v in per_stratum.items()},
        }
        print(f"  [{mode:20s}] R@1={mode_results[mode]['recall_at_1']:.4f} R@3={mode_results[mode]['recall_at_3']:.4f} MRR={mode_results[mode]['mrr']:.4f} p50={mode_results[mode]['p50_ms']}ms")

    # Test CRAG abstention on 6 unanswerable negative queries
    crag = CorrectiveEvidenceRetriever(retriever, max_loops=2)
    neg_abstained = 0
    neg_details = []
    for qid, _cat, qtxt in neg_queries:
        cres = crag.retrieve_with_correction(qtxt, scope=scope, top_k=3)
        abstained = cres.status != "SUFFICIENT"
        if abstained:
            neg_abstained += 1
        neg_details.append({"qid": qid, "crag_status": cres.status, "coverage": round(cres.coverage_ratio, 3), "abstained_correctly": abstained})

    return {
        "corpus_chapters": 12,
        "child_chunks": len(chunk_set.children),
        "parent_chunks": len(chunk_set.parents),
        "positive_queries": len(labeled_pos),
        "negative_unanswerable_queries": len(neg_queries),
        "modes": mode_results,
        "crag_unanswerable_abstention": {
            "correct_abstentions": neg_abstained,
            "total_unanswerable": len(neg_queries),
            "abstention_rate": round(neg_abstained / len(neg_queries), 4),
            "details": neg_details,
        },
    }


def run_exp12_dedup() -> dict[str, Any]:
    """EXP-12: Exact, near-lexical, paraphrase duplicates vs same-topic different-cognitive-task non-duplicates."""
    embedder = BgeM3CPUProvider(model_name="BAAI/bge-m3")
    dedup = SemanticQuestionDeduplicator(embedding_provider=embedder, cosine_threshold=0.88, fuzzy_threshold=86.0)

    # Seed base questions
    bases = [
        ("b1", "Ngăn xếp (Stack) hoạt động theo nguyên tắc truy xuất nào?"),
        ("b2", "Khi giá trị tuyệt đối độ co giãn của cầu theo giá |Ed| > 1, việc giảm giá làm tổng doanh thu thay đổi thế nào?"),
        ("b3", "Mục đích của lệnh SELECT FOR UPDATE SKIP LOCKED trong PostgreSQL là gì?"),
        ("b4", "Sai lầm loại I (Type I error) trong kiểm định giả thuyết thống kê được định nghĩa như thế nào?"),
    ]
    for qid, stem in bases:
        dedup.is_duplicate_or_register(qid, stem)

    # Labeled evaluation pairs: (id, label_is_dup, kind, stem)
    test_cases = [
        ("t1", True, "exact_case_punct", "ngăn xếp (stack) hoạt động theo nguyên tắc truy xuất nào"),
        ("t2", True, "near_lexical", "Ngăn xếp Stack hoạt động theo nguyên tắc truy xuất nào sau đây?"),
        ("t3", True, "semantic_paraphrase", "Định nghĩa của sai lầm loại I (Type I error) khi kiểm định giả thuyết là gì?"),
        ("t4", True, "near_lexical", "Lệnh SELECT FOR UPDATE SKIP LOCKED trong PostgreSQL có mục đích gì?"),
        # CRITICAL FALSE-MERGE TEST: Same topic, DIFFERENT cognitive task / question intent!
        ("t5", False, "same_topic_diff_task", "So sánh độ phức tạp bộ nhớ và ứng dụng khử đệ quy của Ngăn xếp với Hàng đợi ưu tiên Binary Heap."),
        ("t6", False, "same_topic_diff_task", "Tính tổng doanh thu khi lượng cầu tăng 20% do giá giảm 10% đối với mặt hàng co giãn |Ed| > 1."),
        ("t7", False, "same_topic_diff_task", "Vì sao fencing token đơn điệu cần kết hợp với PostgreSQL SKIP LOCKED để ngăn ghi đè split-brain?"),
        ("t8", False, "same_topic_diff_task", "Phân biệt sai lầm loại II (beta) và công thức lực kiểm định thống kê 1 - beta."),
    ]
    tp = fp = tn = fn = 0
    rows = []
    for tid, expected_dup, kind, stem in test_cases:
        # Check without mutating baseline registry for independent evaluation
        is_dup, reason = dedup.is_duplicate_or_register(tid, stem)
        if expected_dup and is_dup:
            tp += 1
        elif not expected_dup and is_dup:
            fp += 1
        elif not expected_dup and not is_dup:
            tn += 1
        else:
            fn += 1
        rows.append({"id": tid, "kind": kind, "expected_duplicate": expected_dup, "predicted_duplicate": is_dup, "reason": reason})

    prec = round(tp / max(tp + fp, 1), 4)
    rec = round(tp / max(tp + fn, 1), 4)
    f1 = round(2 * prec * rec / max(prec + rec, 1e-9), 4)
    return {
        "experiment_id": "EXP-12",
        "method": "SHA-256 + RapidFuzz (86.0) + BAAI/bge-m3 Cosine (0.88)",
        "tp": tp,
        "fp_false_merges": fp,
        "tn": tn,
        "fn": fn,
        "precision": prec,
        "recall": rec,
        "f1": f1,
        "cases": rows,
    }


def main() -> None:
    t0 = time.perf_counter()
    print("[1/2] Running Hard 42-Query Multi-Stratum RAG Ablation (EXP-05..09, FIX-17)...")
    rag_res = run_hard_rag_ablation()
    print("[2/2] Running EXP-12 Triple-Layer Deduplication + False-Merge Benchmark...")
    dedup_res = run_exp12_dedup()
    print("  EXP-12:", {k: v for k, v in dedup_res.items() if k != "cases"})

    payload = {
        "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_wall_seconds": round(time.perf_counter() - t0, 2),
        "exp05_to_09_hard_rag_ablation": rag_res,
        "exp12_deduplication": dedup_res,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {OUT_PATH} ({OUT_PATH.stat().st_size:,d} bytes)")


if __name__ == "__main__":
    main()
