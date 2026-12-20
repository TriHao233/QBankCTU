# RAG TECHNICAL SPECIFICATION · V3.1

[09_RAG_TECHNICAL_SPECIFICATION](../review-package/09_RAG_TECHNICAL_SPECIFICATION.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Lượt | Cách xếp hạng | Có đáp án | Đúng @1 | MRR |
| --- | --- | --- | --- | --- |
| bge | bge | 80 | 77 | 0.9812 |
| bge | sparse | 80 | 76 | 0.9604 |
| bge | bm25 | 80 | 72 | 0.9347 |
| bge | rrf | 80 | 77 | 0.9792 |
| e5 | e5 | 80 | 74 | 0.9573 |
| e5 | bm25 | 80 | 72 | 0.9347 |


| Cách | Đủ nguồn /80 | Từ chối /25 | Tổng |
| --- | --- | --- | --- |
| bge | 80 | 0 | 105 |
| bm25 | 77 | 1 | 105 |
| corrective_proxy | 70 | 23 | 105 |
| direct | 0 | 25 | 105 |
| fixed | 11 | 1 | 105 |
| flat | 20 | 1 | 105 |
| naive | 8 | 0 | 105 |
| parent_child | 76 | 1 | 105 |
| rrf | 79 | 0 | 105 |


### Qwen và câu trả lời có dẫn chứng

| Chiến lược | Chỉ số | Từ chối | Từ khóa tham chiếu | Có nguồn | Đạt quy tắc kỹ thuật | ms |
| --- | --- | --- | --- | --- | --- | --- |
| direct | 0 | True | False | False | False | 5435.61 |
| naive | 0 | True | True | False | False | 659.85 |
| fixed | 0 | True | False | False | False | 593.34 |
| flat | 0 | True | False | False | False | 562.6 |
| parent_child | 0 | True | False | False | False | 563.78 |
| bge | 0 | True | False | False | False | 593.81 |
| bm25 | 0 | True | False | False | False | 546.66 |
| rrf | 0 | True | False | False | False | 518.59 |
| corrective_proxy | 0 | True | False | False | False | 501.04 |
| direct | 6 | True | True | False | False | 751.11 |
| naive | 6 | True | False | False | False | 489.78 |
| fixed | 6 | True | False | False | False | 530.35 |
| flat | 6 | True | False | False | False | 578.76 |
| parent_child | 6 | True | False | False | False | 462.01 |
| bge | 6 | True | False | False | False | 498.35 |
| bm25 | 6 | True | False | False | False | 486.96 |
| rrf | 6 | True | False | False | False | 517.65 |
| corrective_proxy | 6 | True | True | False | False | 722.32 |
| direct | 80 | True | True | False | True | 538.75 |
| naive | 80 | True | True | False | True | 516.06 |
| fixed | 80 | True | True | False | True | 660.83 |
| flat | 80 | True | True | False | True | 696.4 |
| parent_child | 80 | True | True | False | True | 584.68 |
| bge | 80 | True | True | False | True | 586.55 |
| bm25 | 80 | True | True | False | True | 641.2 |
| rrf | 80 | True | True | False | True | 599.22 |
| corrective_proxy | 80 | True | True | False | True | 616.56 |

Cả 27 phản hồi có cờ abstain. Ba phản hồi vừa từ chối vừa trả lời, không có trích dẫn đạt quy tắc cho 18 trường hợp có đáp án. 9/9 ca âm có cờ từ chối. Đây là thí nghiệm chẩn đoán 3 truy vấn × 9 cách, không suy ra accuracy chung. Xem ACT-09 và raw.answer-probe.
