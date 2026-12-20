# CHUNKING STRATEGY · V3.1

[09_RAG_TECHNICAL_SPECIFICATION](../review-package/09_RAG_TECHNICAL_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Kho truy vấn được giới hạn theo subject và document_version. Tách parent và child, embedding BGE-M3 1024 chiều. Xếp hạng BM25 và dense được hợp nhất theo tổng nghịch đảo thứ hạng rồi rerank bằng BGE-Reranker-v2-M3. Tìm kiếm hiệu chỉnh không được dùng độ trùng từ làm phán quyết đúng. Khi thiếu nguồn, abstain hoặc chặn đánh giá. Xem mã hybrid_v3, pgvector_store và corrective trong 18. Kế hoạch EXPLAIN dưới đây là truy vấn chẩn đoán cùng phạm vi trên tập nhỏ, không chứng minh mỗi lượt runtime dùng HNSW.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Chiến lược Structure-Aware Parent-Child Chunking

Triển khai tại `backend/modules/rag/parent_child.py`:
- **Thông số khởi điểm:** Child target 400 tokens (dải 300–500 tokens), Parent tối đa 1400 tokens (dải 1000–1500 tokens), overlap 10% căn chỉnh theo ranh giới câu (`_tail_overlap_text`).
- **Bảo vệ đơn vị nguyên tử (`_group_atomic_units`):** Tự động bó các khối không được tách rời: (1) lời dẫn ngắn + công thức + câu điều kiện `"trong đó..."`/`"where..."`; (2) tiêu đề/chú thích + bảng biểu; (3) khối mã nguồn.
- **Loại bỏ lỗi cắt cứng theo trang PDF:** Các đoạn văn liên tiếp thuộc cùng `section_id` đi qua trang 1 -> trang 2 được nối mạch mượt mà (`crosses_page_boundary=True`, `page_numbers=[1, 2]`), khắc phục lỗi `flush_pending()` cứng ở mỗi ranh giới trang của AS-IS.
- **Bảo toàn nguồn:** Mọi Child và Parent lưu `document_version_id`, `heading_path`, `block_ids`, `source_span_ids` và `content_hash`.
