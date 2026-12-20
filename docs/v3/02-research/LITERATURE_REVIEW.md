# LITERATURE REVIEW · V3.1

[14_ACADEMIC_FOUNDATION_AND_REFERENCES](../review-package/14_ACADEMIC_FOUNDATION_AND_REFERENCES.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Hai giảng viên độc lập chấm ẩn danh trên tài liệu nguồn, không xem dự đoán của AI. Lưu nhãn riêng kèm lý do và ID, chuyển bất đồng cho người phân xử. Đóng băng theo cụm tài liệu, tách 200 hiệu chuẩn và 300 giữ lại trước khi đánh giá. Cần 250 hợp lệ và 250 lỗi theo phân tầng đã đăng ký. Tệp BLIND_CANDIDATES.csv chỉ có 44 nháp kỹ thuật từ một corpus, không đủ cho cách chia này.

Dương tính là câu lỗi. FAR = FN/(TP+FN), FRR = FP/(FP+TN), lỗi trong tập nhận = FN/(TN+FN). Báo tử số, mẫu số và Wilson 95% cho từng tỷ lệ. Tách lỗi kỹ thuật khỏi ma trận. Báo κ người–người và AI–người riêng, mục tiêu ≥0,80. Chưa có nhãn, các tỷ lệ trên và độ khó thực nghiệm đều NOT_MEASURED. E01–E08 gồm sinh trực tiếp, RAG, RAG nâng cao, tự chấm đối chứng, kiểm định độc lập, QQAF, sửa và duyệt giảng viên.

---

## Tư liệu thiết kế lịch sử, ngoài kết quả nghiệm thu

<!-- design-only -->
# QBankCTU V3 — Literature Review & Related Works

## 1. Automatic Question Generation (AQG) for Education

Systematic reviews of educational AQG (Kurdi et al., 2020, S15) classify question generation approaches across linguistic rule-based, template-based, neural sequence-to-sequence, and modern LLM-driven paradigms. A recurring finding across the literature is that **fluency does not equal pedagogical validity**: generated items routinely fail on factual accuracy, answer uniqueness, distractor plausibility, and cognitive-level (Bloom) fidelity unless verified by structured evaluation and human educators.

## 2. Educational Assessment & Item-Writing Theory

- **Item-Writing Guidelines (Haladyna et al., 2002, S01; NBME, 2020, S02; Gottlieb et al., 2023, S11):** Empirical syntheses establish concrete technical item flaws that introduce *construct-irrelevant variance* (AERA/APA/NCME, 2014, S03): ambiguous stems, double negatives, unfocused lead-ins, grammatical cues, length bias in the keyed answer, implausible distractors, absolute terms ("always"/"never"), and "all/none of the above".
- **Revised Bloom's Taxonomy (Anderson & Krathwohl, 2001, S07; Krathwohl, 2002, S08):** Separates the **Cognitive Process Dimension** (Remember, Understand, Apply, Analyze, Evaluate, Create) from the **Knowledge Dimension** (Factual, Conceptual, Procedural, Metacognitive). Critically, cognitive level depends on the mental operation required to solve the item relative to the learner's prior instruction—not merely the presence of an action verb in the stem.
- **Constructive Alignment (Biggs, 1996, S09) & Evidence-Centered Design (Mislevy et al., 2003, S10):** Assessment items must align explicitly with Course Learning Outcomes (CLOs) and elicit observable evidence of targeted competencies via well-formed tasks and scoring rubrics.
- **Interoperability vs Pedagogical Quality (1EdTech QTI 3.0, S12):** Technical response interactions (choice, match, order, text-entry, gap-match) govern data structure and machine scoring, whereas pedagogical quality governs measurement validity.

## 3. Retrieval-Augmented Generation (RAG) & Document Intelligence

- **RAG Grounding (Lewis et al., 2020, S16):** Grounding generation in retrieved non-parametric evidence mitigates closed-book hallucination and enables source provenance tracking.
- **Multilingual Dense + Sparse Hybrid Retrieval (Chen et al., 2024, S17; Robertson & Zaragoza, 2009, S19; Cormack et al., 2009, S18):** Dense semantic retrieval (`BAAI/bge-m3`) captures paraphrase and cross-lingual semantics across Vietnamese and English, while exact **Okapi BM25** preserves rare technical symbols, identifiers, and exact definitions. **Reciprocal Rank Fusion** (`RRF(d) = Σ 1/(k + rank_i(d))`, `k=60`) combines heterogeneous ranked lists without brittle uncalibrated score interpolation.
- **HNSW Vector Indexing (Malkov & Yashunin, 2020, S20):** Logarithmic approximate nearest-neighbor graph search, integrated transactionally inside PostgreSQL via `pgvector`.
- **Document Intelligence (Auer et al., 2024, S21):** Preserving document hierarchy, tables, code blocks, and mathematical formulas in a canonical structure prevents destructive plain-text flattening before chunking.
- **Corrective Retrieval (Yan et al., 2024, S23):** Evaluating retrieval sufficiency before generation prevents forcing LLMs to hallucinate answers when retrieved context is sparse or contradictory.

## 4. Independent LLM-as-a-Judge & Human-in-the-loop Governance

Zheng et al. (2023, S22) demonstrate systematic failure modes of single-model LLM-as-a-Judge: **self-enhancement bias** (a model favors its own outputs), **position bias**, **verbosity bias**, and reasoning limitations. Our AS-IS runtime audit confirmed this directly: `qwen3:8b` scored an intentionally inverted wrong answer `answer_correctness = 0.75`. Consequently, QBankCTU V3 mandates:
1. **Model Separation:** Evaluator LLM (Model B) comes from a distinct model family from Generator LLM (Model A).
2. **Independent Blind Solving:** Evaluator solves the item from independently retrieved source evidence *without seeing* the generator's keyed answer or explanation.
3. **Deterministic Backend Control:** Hard Quality Gate, weighted scoring, and state transitions execute in deterministic backend code—never delegated to LLM free-text output (OWASP LLM06 Excessive Agency, S27; NIST AI RMF, S28).
4. **Human-in-the-loop Approval:** Only authorized lecturers promote `AI_VERIFIED` items to `COMPLETE` official question-bank status using an unchecked structured checklist.
