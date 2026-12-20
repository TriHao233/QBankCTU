# THEORETICAL FOUNDATION · V3.1

[14_ACADEMIC_FOUNDATION_AND_REFERENCES](../review-package/14_ACADEMIC_FOUNDATION_AND_REFERENCES.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Hai giảng viên độc lập chấm ẩn danh trên tài liệu nguồn, không xem dự đoán của AI. Lưu nhãn riêng kèm lý do và ID, chuyển bất đồng cho người phân xử. Đóng băng theo cụm tài liệu, tách 200 hiệu chuẩn và 300 giữ lại trước khi đánh giá. Cần 250 hợp lệ và 250 lỗi theo phân tầng đã đăng ký. Tệp BLIND_CANDIDATES.csv chỉ có 44 nháp kỹ thuật từ một corpus, không đủ cho cách chia này.

Dương tính là câu lỗi. FAR = FN/(TP+FN), FRR = FP/(FP+TN), lỗi trong tập nhận = FN/(TN+FN). Báo tử số, mẫu số và Wilson 95% cho từng tỷ lệ. Tách lỗi kỹ thuật khỏi ma trận. Báo κ người–người và AI–người riêng, mục tiêu ≥0,80. Chưa có nhãn, các tỷ lệ trên và độ khó thực nghiệm đều NOT_MEASURED. E01–E08 gồm sinh trực tiếp, RAG, RAG nâng cao, tự chấm đối chứng, kiểm định độc lập, QQAF, sửa và duyệt giảng viên.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Theoretical Foundation

## 1. Educational Assessment Foundations
- **Revised Bloom's Taxonomy (S07, S08):** Two-dimensional matrix `(Knowledge Dimension ∈ {Factual, Conceptual, Procedural, Metacognitive}) × (Cognitive Process ∈ {Remember, Understand, Apply, Analyze, Evaluate, Create})`. QBankCTU records `requested_bloom_level`, `generated_bloom_level`, `evaluated_bloom_level`, `approved_bloom_level`, and `bloom_evaluation_reason` separately instead of overwriting the label.
- **Constructive Alignment (S09):** Every official question binds to an active Official CLO (`primary_clo_id`) whose `bloom_target` caps permissible cognitive levels. AI may only propose alignments; lecturers approve them.
- **Evidence-Centered Design Mapping (S10):**
  - *Competency/Student Target* → Subject CLO + Revised Bloom level + Knowledge Unit.
  - *Task Model* → Question Blueprint item + Discriminated-Union Response Schema (`TYPE-01..TYPE-07`).
  - *Evidence Model* → QQAF V1.0 71-criterion rubric + Blind Solver verification + Hard Quality Gate + Human Review Checklist.
- **Predicted vs Empirical Difficulty (S03):** Predicted difficulty is estimated a priori from knowledge complexity, reasoning steps, concept count, prerequisites, abstraction, calculation load, and distractor plausibility. `empirical_difficulty` remains `NULL` until real student exam response data are collected.

## 2. Information Retrieval & RAG Mathematical Foundations
- **Okapi BM25 (Robertson & Zaragoza, 2009, S19):**
  $$\text{BM25}(q, d) = \sum_{t \in q} \text{IDF}(t) \cdot \frac{f(t, d) \cdot (k_1 + 1)}{f(t, d) + k_1 \cdot \left(1 - b + b \cdot \frac{|d|}{\text{avgdl}}\right)}$$
  with $\text{IDF}(t) = \ln\left(1 + \frac{N - n(t) + 0.5}{n(t) + 0.5}\right)$, baseline $k_1 = 1.5$, $b = 0.75$.
- **Dense Cosine Similarity (`BAAI/bge-m3`, S17):** L2-normalized 1024-dim vectors $\hat{u}, \hat{v} \in \mathbb{R}^{1024}$, $\text{sim}(q, d) = \hat{u}^\top \hat{v}$, indexed via **HNSW** (S20) in `pgvector`.
- **Reciprocal Rank Fusion (Cormack et al., 2009, S18):**
  $$\text{RRF}(d) = \sum_{r \in \mathcal{R}} \frac{1}{k + \text{rank}_r(d)}, \quad k = 60$$
- **Retrieval Evaluation Metrics:** `Recall@K`, `Precision@K`, `MRR`, `nDCG@K`, `Evidence Recall`.

## 3. Constraint Optimization Foundation (Question Blueprint & Exam Assembly)
Formulated as an Integer Linear / Constraint Satisfaction & Optimization Problem (CP-SAT, S32):
- Decision variables $x_{u, c, b, t, d} \in \mathbb{Z}_{\ge 0}$ representing question count assigned to Knowledge Unit $u$, CLO $c$, Bloom $b$, Question Type $t$, Difficulty $d$.
- **Hard constraints:** Available unit capacity ($x_u \le \text{cap}_u$), subject/document scope, supported `(type, bloom)` compatibility matrix, CLO `bloom_target` ceiling, exact total count when feasible.
- **Soft objective:** Maximize unique Knowledge Unit coverage, chapter/CLO balance, unit importance weight, and difficulty diversity while penalizing concentration/duplication.
- **Explicit Infeasibility:** If no assignment satisfies hard constraints, return `INFEASIBLE` or `PARTIALLY_FEASIBLE` with minimal conflicting constraint explanations—never silently dropping constraints.

## 4. Quality Evaluation & Statistical Foundations
- **QQAF V1.0 Weighted Quality Score:**
  $$Q = \sum_{g \in \mathcal{G}_{\text{app}}} \tilde{w}_g \cdot S_g, \quad \tilde{w}_g = \frac{w_g}{\sum_{h \in \mathcal{G}_{\text{app}}} w_h}$$
  with baseline group weights $w = (A:0.25, B:0.20, C:0.15, D:0.15, E:0.15, F:0.05, G:0.05)$, excluding `NOT_APPLICABLE` criteria per the Applicability Matrix, penalizing `UNKNOWN` (never treated as `PASS`), and preventing double-counting across overlapping criteria.
- **Inter-Rater Reliability (Cohen's $\kappa$, S24):** $\kappa = \frac{p_o - p_e}{1 - p_e}$.
- **Wilson Score 95% Confidence Interval (S25):**
  $$\frac{\hat{p} + \frac{z^2}{2n} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}, \quad z = 1.96$$
- **Evaluator Confusion Matrix Convention:** Positive class = *defective item requiring detection*.
  - $\text{FAR (False Acceptance Rate)} = \frac{FN}{TP + FN}$, $\text{FRR (False Rejection Rate)} = \frac{FP}{FP + TN}$, plus **Accepted-Set Error Rate** $= \frac{FN}{TN + FN}$.
