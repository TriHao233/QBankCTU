# GEN-EVAL-PERF-01 — protocol và phân tích timing lịch sử

Dữ liệu cũ được đọc trực tiếp từ ZIP NCKH: 56 lượt sinh, 21 lượt kiểm định; chúng không dùng rubric/pipeline mới. Đây là phân tích trước thực nghiệm, không phải calibration V1. Không ghép trung bình hai tập khác nhau thành latency end-to-end.

| Loại | n sinh | Mean sinh (s) | n eval | Mean eval (s) | n verified lần đầu |
|---|---:|---:|---:|---:|---:|
| SINGLE_BEST_ANSWER | 8 | 14.638 | 3 | 74.051 | 1 |
| MULTIPLE_RESPONSE | 8 | 20.183 | 3 | 80.705 | 1 |
| TRUE_FALSE | 8 | 8.65 | 3 | 65.132 | 0 |
| FILL_IN_THE_BLANK | 8 | 11.994 | 3 | 66.381 | 0 |
| MATCHING | 8 | 39.897 | 3 | 82.056 | 0 |
| ORDERING | 8 | 13.675 | 3 | 91.493 | 0 |
| SCENARIO_BASED | 8 | 19.996 | 3 | 54.948 | 0 |

## Targets

| Type | Gen mean diagnostic | Eval mean diagnostic | Terminal mean cap | Slot max | Verified/hour floor |
|---|---:|---:|---:|---:|---:|
| SINGLE_BEST_ANSWER | 35 | 100 | 180 | 360 | 8 |
| MULTIPLE_RESPONSE | 45 | 120 | 220 | 440 | 6 |
| TRUE_FALSE | 30 | 90 | 160 | 320 | 9 |
| FILL_IN_THE_BLANK | 35 | 105 | 190 | 380 | 7 |
| MATCHING | 50 | 140 | 260 | 520 | 5 |
| ORDERING | 50 | 140 | 260 | 520 | 5 |
| SCENARIO_BASED | 60 | 170 | 320 | 640 | 4 |

Giữ các target V3.3 trước đó, không chỉnh sau holdout. Chưa phải measured targets. Cần chạy calibration 14 slots (mỗi type 2, VI/EN, khác nguồn holdout), proposed cap 7260s; official 56 slots (8/type), proposed cap 27240s, gồm setup/cleanup, không tự cấp quyền chi ngân sách. Trước thực thi owner duyệt caps và ngưỡng; agent prereg exact source/slots/model digests/seed/step calls/token limits/timeouts, expected evaluation policy, resource envelope. Nếu không đủ thời gian, báo thiếu, không tự tăng cap. Không tiến hành đồng thời hai LLM GPU. Nếu calibration không đạt: ADR và chỉnh candidate hoặc đề xuất thay đổi gate prospective cần owner duyệt; không thay đổi sau official run.

Đo thời gian từ accepted tới terminal committed outcome của mọi slot, latency stage riêng, sum wall của toàn cohort để tính verified/hour. Cùng workload theo type (có switch/load/queue); report mean/P50/P95/max, yield, incomplete, failed, per-verified seconds; no zero denominators treated PASS. G06 cohort dùng chung nếu instrumentation đúng. Throughput floor và yield ≥40% đồng thời; không lấy số câu draft thay verified. Slot timeout hoặc cap abort là fail/incomplete, không loại khỏi denominator. Actual V1 attempts = 0.
