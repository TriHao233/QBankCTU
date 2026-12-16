from modules.generation.postprocessing import (
    prepare_candidate_for_validation,
    reattach_supporting_evidence,
    sanitize_generated_question_text,
    validate_pedagogical_value,
)


def test_sanitize_strips_meta_source_prefix():
    assert sanitize_generated_question_text(
        "Theo nội dung trên, ngăn xếp tuân theo nguyên tắc LIFO."
    ) == "Ngăn xếp tuân theo nguyên tắc LIFO."


def test_prepare_aligns_near_verbatim_source_context():
    context = (
        "Mục lục: Chương 1\n"
        "Nội dung: Ngăn xếp (Stack) tuân theo nguyên tắc LIFO (Last In First Out).\n"
        "---\n"
    )
    item = {
        "question": "Theo tài liệu, ngăn xếp (Stack) tuân theo nguyên tắc LIFO (Last In First Out).",
        "source_context": "Ngăn xếp (Stack) tuân theo nguyên tắc LIFO (Last In First Out).",
        "source_keywords": ["Ngăn xếp (Stack)"],
        "correct_answer": "A",
        "explanation": "ok",
    }
    prepared = prepare_candidate_for_validation(item, context_text=context)
    assert prepared["question"].startswith("Ngăn xếp")
    assert "LIFO" in prepared["source_context"]


def test_rejects_chapter_objective_question_stem():
    errors = validate_pedagogical_value(
        {
            "question": "Sau khi học xong chương này, sinh viên cần đạt được mục tiêu nào sau đây?",
            "source_context": "Ngăn xếp tuân theo nguyên tắc LIFO.",
        },
        candidate_index=1,
    )
    assert any(error.code == "LOW_PEDAGOGICAL_VALUE" for error in errors)


def test_rejects_objective_list_evidence():
    errors = validate_pedagogical_value(
        {
            "question": "Kiểu dữ liệu trừu tượng nào được nêu trong nội dung?",
            "source_context": (
                "Sau khi học xong chương này, sinh viên\n"
                "- Nắm vững các kiểu dữ liệu trừu tượng như: danh sách, ngăn xếp, hàng đợi.\n"
                "- Cài đặt các kiểu dữ liệu bằng ngôn ngữ lập trình cụ thể."
            ),
        },
        candidate_index=1,
    )
    assert any(error.code == "OBJECTIVE_LIST_EVIDENCE" for error in errors)


def test_keeps_theory_grounded_question():
    errors = validate_pedagogical_value(
        {
            "question": "Ngăn xếp tuân theo nguyên tắc tổ chức nào?",
            "source_context": "Ngăn xếp (Stack) tuân theo nguyên tắc LIFO (Last In First Out).",
        },
        candidate_index=1,
    )
    assert errors == []


def test_reattaches_theory_evidence_instead_of_overview():
    context = (
        "Mục lục: Tổng quan\n"
        "Nội dung: Môn học cấu trúc dữ liệu cung cấp cho sinh viên kiến thức cơ bản về các kiểu dữ liệu trừu tượng.\n"
        "---\n"
        "Mục lục: Ngăn xếp\n"
        "Nội dung: Ngăn xếp (Stack) tuân theo nguyên tắc LIFO (Last In First Out). "
        "Phép toán Push thêm phần tử vào đỉnh ngăn xếp.\n"
        "---\n"
    )
    item = {
        "question": "Ngăn xếp tuân theo nguyên tắc tổ chức nào?",
        "options": {"A": "FIFO", "B": "LIFO", "C": "Random", "D": "Priority"},
        "correct_answer": "B",
        "explanation": "Ngăn xếp dùng LIFO.",
        "source_context": (
            "Môn học cấu trúc dữ liệu cung cấp cho sinh viên kiến thức cơ bản về các kiểu dữ liệu trừu tượng."
        ),
    }
    repaired = reattach_supporting_evidence(item, context_text=context)
    assert repaired is not None
    assert "LIFO" in repaired

    prepared = prepare_candidate_for_validation(item, context_text=context)
    assert "LIFO" in prepared["source_context"]
    assert validate_pedagogical_value(prepared, candidate_index=1) == []

