# EVALUATOR PROMPT SPECIFICATION · V3.1

[13_AI_EVALUATION_AND_HUMAN_REVIEW](../review-package/13_AI_EVALUATION_AND_HUMAN_REVIEW.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

| Model | N | Lỗi | Thiếu | p95 giây | Theo ngôn ngữ |
| --- | --- | --- | --- | --- | --- |
| Gemma 3 / cặp | 14 | 12 | 2 | 100.36 | {'vi EVALUATION_ERROR': 6, 'vi EVALUATION_INCOMPLETE': 1, 'en EVALUATION_ERROR': 6, 'en EVALUATION_INCOMPLETE': 1} |
| Llama 3.2 / cặp | 14 | 4 | 10 | 79.19 | {'vi EVALUATION_ERROR': 1, 'vi EVALUATION_INCOMPLETE': 6, 'en EVALUATION_INCOMPLETE': 4, 'en EVALUATION_ERROR': 3} |
| Gemma 3 / tất cả | 44 | 41 | 3 | 95.78 | {'vi EVALUATION_ERROR': 19, 'vi EVALUATION_INCOMPLETE': 2, 'en EVALUATION_ERROR': 22, 'en EVALUATION_INCOMPLETE': 1} |
