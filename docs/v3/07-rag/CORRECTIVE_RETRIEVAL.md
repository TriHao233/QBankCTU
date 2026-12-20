# CORRECTIVE RETRIEVAL · V3.1

[09_RAG_TECHNICAL_SPECIFICATION](../review-package/09_RAG_TECHNICAL_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Kho truy vấn được giới hạn theo subject và document_version. Tách parent và child, embedding BGE-M3 1024 chiều. Xếp hạng BM25 và dense được hợp nhất theo tổng nghịch đảo thứ hạng rồi rerank bằng BGE-Reranker-v2-M3. Tìm kiếm hiệu chỉnh không được dùng độ trùng từ làm phán quyết đúng. Khi thiếu nguồn, abstain hoặc chặn đánh giá. Xem mã hybrid_v3, pgvector_store và corrective trong 18. Kế hoạch EXPLAIN dưới đây là truy vấn chẩn đoán cùng phạm vi trên tập nhỏ, không chứng minh mỗi lượt runtime dùng HNSW.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Truy xuất Bằng chứng Sửa lỗi Có giới hạn (CRAG)

Triển khai tại `backend/modules/rag/corrective.py` lấy cảm hứng từ Corrective RAG (Yan et al., 2024 [S23]) nhưng điều chỉnh an toàn cho khảo thí đại học:
- **Giới hạn nghiêm ngặt:** Tối đa `max_loops = 2` vòng truy xuất và **khóa chặt trong `RetrievalScope`** (không gọi web search ngoài học liệu học phần).
- **Bốn trạng thái nhận thức luận tách bạch:**
  1. `SUFFICIENT`: Độ phủ thuật ngữ nội dung đạt ngưỡng (>= 0.55) và không phát hiện mâu thuẫn cực tính/số liệu.
  2. `CONTRADICTORY`: Phát hiện mâu thuẫn cực tính phủ định hoặc sai lệch giá trị số trực tiếp với bằng chứng có độ khớp cao.
  3. `UNRESOLVED`: Phủ một phần (0.25–0.54) sau khi hết ngân sách vòng truy xuất.
  4. `INSUFFICIENT`: Không tìm thấy bằng chứng phù hợp (< 0.25) — **tuyệt đối không đánh đồng thiếu bằng chứng với sai thực tế (`CONTRADICTORY`)**.
