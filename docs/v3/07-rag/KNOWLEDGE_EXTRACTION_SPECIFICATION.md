# KNOWLEDGE EXTRACTION SPECIFICATION · V3.1

[09_RAG_TECHNICAL_SPECIFICATION](../review-package/09_RAG_TECHNICAL_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Kho truy vấn được giới hạn theo subject và document_version. Tách parent và child, embedding BGE-M3 1024 chiều. Xếp hạng BM25 và dense được hợp nhất theo tổng nghịch đảo thứ hạng rồi rerank bằng BGE-Reranker-v2-M3. Tìm kiếm hiệu chỉnh không được dùng độ trùng từ làm phán quyết đúng. Khi thiếu nguồn, abstain hoặc chặn đánh giá. Xem mã hybrid_v3, pgvector_store và corrective trong 18. Kế hoạch EXPLAIN dưới đây là truy vấn chẩn đoán cùng phạm vi trên tập nhỏ, không chứng minh mỗi lượt runtime dùng HNSW.
