"""CTU Moodle XML export shape checks."""

from modules.questions.moodle_xml_export import build_moodle_xml, build_moodle_xml_question


def _version(assessment_type: str, content: str, question_data: dict) -> dict:
    return {
        "content": content,
        "classification": {"assessment_type": assessment_type},
        "question_data": question_data,
    }


def test_multichoice_exports_ctu_fields_and_cdata():
    question = {"question_code": "Q-MCQ-1"}
    version = _version(
        "TRAC_NGHIEM",
        "Chọn đáp án đúng",
        {
            "options": {"A": "Một", "B": "Hai"},
            "correct_answer": "A",
            "explanation": "Vì A",
        },
    )
    xml = build_moodle_xml(question, version)
    assert 'type="multichoice"' in xml
    assert "<![CDATA[" in xml
    assert "<single>true</single>" in xml
    assert "<answernumbering>abc</answernumbering>" in xml
    assert "<showstandardinstruction>1</showstandardinstruction>" in xml
    assert 'fraction="100"' in xml
    assert "Câu trả lời của bạn đúng" in xml


def test_truefalse_uses_moodle_auto_format():
    question = {"question_code": "Q-TF-1"}
    version = _version(
        "DUNG_SAI",
        "Khẳng định này đúng?",
        {"options": {"A": "Đúng", "B": "Sai"}, "correct_answer": "B"},
    )
    xml = build_moodle_xml_question(question, version)
    assert 'type="truefalse"' in xml
    assert 'format="moodle_auto_format"' in xml
    assert "<text>false</text>" in xml
    assert 'fraction="100"' in xml


def test_dien_khuyet_exports_gapselect_with_placeholder():
    question = {"question_code": "Q-FILL-1"}
    version = _version(
        "DIEN_KHUYET",
        "Ngăn xếp tuân theo nguyên tắc _____.",
        {"options": None, "correct_answer": "LIFO"},
    )
    xml = build_moodle_xml_question(question, version)
    assert 'type="gapselect"' in xml
    assert "[[1]]" in xml
    assert "_____" not in xml
    assert "<selectoption>" in xml
    assert "<text>LIFO</text>" in xml
    assert "<group>1</group>" in xml


def test_ghep_cot_exports_matching_pairs():
    question = {"question_code": "Q-MATCH-1"}
    version = _version(
        "GHEP_COT",
        "Ghép thuật ngữ với mô tả",
        {
            "options": {
                "1": "Push",
                "2": "Pop",
                "a": "Thêm phần tử",
                "b": "Lấy phần tử",
                "c": "Nhiễu",
            },
            "correct_answer": "1-a, 2-b",
        },
    )
    xml = build_moodle_xml_question(question, version)
    assert 'type="matching"' in xml
    assert "<subquestion format=\"html\">" in xml
    assert "Push" in xml
    assert "<text>Thêm phần tử</text>" in xml
    assert "<text>Lấy phần tử</text>" in xml


def test_sap_xep_exports_matching_steps():
    question = {"question_code": "Q-ORDER-1"}
    version = _version(
        "SAP_XEP",
        "Sắp xếp các bước",
        {
            "options": {"A": "Khởi tạo", "B": "Duyệt", "C": "Kết thúc"},
            "correct_answer": "A, B, C",
        },
    )
    xml = build_moodle_xml_question(question, version)
    assert 'type="matching"' in xml
    assert "Bước 1" in xml
    assert "Khởi tạo" in xml


def test_nhieu_lua_chon_sets_single_false():
    question = {"question_code": "Q-MULTI-1"}
    version = _version(
        "NHIEU_LUA_CHON",
        "Chọn các đáp án đúng",
        {
            "options": {"A": "Một", "B": "Hai", "C": "Ba"},
            "correct_answer": "A, B",
        },
    )
    xml = build_moodle_xml_question(question, version)
    assert "<single>false</single>" in xml


def test_category_optional_on_quiz_root():
    question = {"question_code": "Q1"}
    version = _version(
        "TRAC_NGHIEM",
        "Câu hỏi",
        {"options": {"A": "X", "B": "Y"}, "correct_answer": "A"},
    )
    xml = build_moodle_xml(question, version, category="$course$/top/CT177H")
    assert 'type="category"' in xml
    assert "$course$/top/CT177H" in xml
