# RRF ALGORITHM · V3.1

[09_RAG_TECHNICAL_SPECIFICATION](../review-package/09_RAG_TECHNICAL_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Kho truy vấn được giới hạn theo subject và document_version. Tách parent và child, embedding BGE-M3 1024 chiều. Xếp hạng BM25 và dense được hợp nhất theo tổng nghịch đảo thứ hạng rồi rerank bằng BGE-Reranker-v2-M3. Tìm kiếm hiệu chỉnh không được dùng độ trùng từ làm phán quyết đúng. Khi thiếu nguồn, abstain hoặc chặn đánh giá. Xem mã hybrid_v3, pgvector_store và corrective trong 18. Kế hoạch EXPLAIN dưới đây là truy vấn chẩn đoán cùng phạm vi trên tập nhỏ, không chứng minh mỗi lượt runtime dùng HNSW.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Thuật toán Hợp nhất Thứ hạng RRF

Triển khai tại `backend/modules/rag/hybrid_v3.py:reciprocal_rank_fusion()` theo Cormack, Clarke & Buettcher (2009) [S18]:
$$\text{RRF}(d) = \sum_{i \in \{\text{Dense}, \text{BM25}\}} \frac{1}{k + \text{rank}_i(d)}, \quad k = 60$$
- **Lý do khoa học:** Điểm cosine similarity nằm trong $[-1, 1]$ còn điểm BM25 không bị chặn trên; cộng tuyến tính trực tiếp bằng trọng số tùy ý sẽ mất ổn định khi đổi độ dài truy vấn hoặc đổi mô hình embedding. RRF chỉ dùng thứ hạng (1-indexed), bất biến với thang đo và giảm tác động của thứ hạng cực trị nhờ hằng số làm mượt $k = 60$.
