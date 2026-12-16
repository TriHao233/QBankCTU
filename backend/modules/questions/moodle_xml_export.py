"""Moodle XML export matching CTU e-Learning quiz XML schema."""

from __future__ import annotations

import html
import re
from typing import Any

TRUE_ANSWER_KEYS = {"A", "TRUE", "T", "ĐÚNG", "DUNG", "ĐUNG"}

FEEDBACK_CORRECT = "<p>Câu trả lời của bạn đúng</p>"
FEEDBACK_PARTIAL = "<p>Câu trả lời của bạn đúng một phần.</p>"
FEEDBACK_INCORRECT = "<p>Câu trả lời của bạn sai.</p>"


def _plain(value: Any) -> str:
    return str(value or "")


def _xml_text(value: Any) -> str:
    return html.escape(_plain(value), quote=False)


def _cdata_html(value: Any) -> str:
    text = _plain(value).strip()
    if not text:
        text = ""
    # Avoid breaking CDATA if content contains the terminator.
    text = text.replace("]]>", "]]]]><![CDATA[>")
    if text and not text.lstrip().startswith("<"):
        text = f"<p>{html.escape(text, quote=False)}</p>"
    elif not text:
        text = "<p></p>"
    return f"<![CDATA[{text}]]>"


def _question_type(version: dict) -> str:
    classification = version.get("classification") or {}
    return str(classification.get("assessment_type") or "").lower()


def _option_text(options: Any, key: str) -> str:
    if isinstance(options, dict):
        return _plain(options.get(key) or options.get(str(key)) or key)
    return _plain(key)


def _answer_keys(correct_answer: Any) -> list[str]:
    return [item.strip().upper() for item in _plain(correct_answer).split(",") if item.strip()]


def _answer_texts(correct_answer: Any) -> list[str]:
    return [item.strip() for item in re.split(r"[;,]", _plain(correct_answer)) if item.strip()]


def _common_header(
    *,
    name: str,
    content: str,
    general_feedback: str = "",
    default_grade: str = "1.0000000",
    penalty: str = "0.3333333",
    idnumber: str = "",
) -> str:
    if general_feedback.strip():
        feedback_inner = f"<text>{_cdata_html(general_feedback)}</text>"
    else:
        feedback_inner = "<text></text>"
    return (
        f"    <name>\n"
        f"      <text>{_xml_text(name)}</text>\n"
        f"    </name>\n"
        f'    <questiontext format="html">\n'
        f"      <text>{_cdata_html(content)}</text>\n"
        f"    </questiontext>\n"
        f'    <generalfeedback format="html">\n'
        f"      {feedback_inner}\n"
        f"    </generalfeedback>\n"
        f"    <defaultgrade>{default_grade}</defaultgrade>\n"
        f"    <penalty>{penalty}</penalty>\n"
        f"    <hidden>0</hidden>\n"
        f"    <idnumber>{_xml_text(idnumber)}</idnumber>"
    )


def _standard_feedbacks(*, with_shownumcorrect: bool = True) -> str:
    shownum = "\n    <shownumcorrect/>" if with_shownumcorrect else ""
    return (
        f'    <correctfeedback format="html">\n'
        f"      <text>{_cdata_html(FEEDBACK_CORRECT)}</text>\n"
        f"    </correctfeedback>\n"
        f'    <partiallycorrectfeedback format="html">\n'
        f"      <text>{_cdata_html(FEEDBACK_PARTIAL)}</text>\n"
        f"    </partiallycorrectfeedback>\n"
        f'    <incorrectfeedback format="html">\n'
        f"      <text>{_cdata_html(FEEDBACK_INCORRECT)}</text>\n"
        f"    </incorrectfeedback>"
        f"{shownum}"
    )


def _html_answer(text: Any, fraction: float | int, *, format_attr: str = "html") -> str:
    body = _cdata_html(text) if format_attr == "html" else _xml_text(text)
    return (
        f'    <answer fraction="{fraction}" format="{format_attr}">\n'
        f"      <text>{body}</text>\n"
        f'      <feedback format="html">\n'
        f"        <text></text>\n"
        f"      </feedback>\n"
        f"    </answer>"
    )


def _truefalse_answer(value: str, fraction: int) -> str:
    return (
        f'    <answer fraction="{fraction}" format="moodle_auto_format">\n'
        f"      <text>{_xml_text(value)}</text>\n"
        f'      <feedback format="html">\n'
        f"        <text></text>\n"
        f"      </feedback>\n"
        f"    </answer>"
    )


def _category_question(category_path: str, info: str = "") -> str:
    info_text = info or f"Danh mục mặc định cho các câu hỏi được chia sẻ trong bối cảnh '{category_path.split('/')[-1]}'."
    return (
        '  <question type="category">\n'
        "    <category>\n"
        f"      <text>{_xml_text(category_path)}</text>\n"
        "    </category>\n"
        '    <info format="moodle_auto_format">\n'
        f"      <text>{_xml_text(info_text)}</text>\n"
        "    </info>\n"
        "    <idnumber></idnumber>\n"
        "  </question>"
    )


def _export_truefalse(name: str, content: str, correct_answer: Any, explanation: str) -> str:
    is_true = _plain(correct_answer).strip().upper() in TRUE_ANSWER_KEYS
    header = _common_header(
        name=name,
        content=content,
        general_feedback=explanation,
        penalty="1.0000000",
    )
    return (
        '  <question type="truefalse">\n'
        f"{header}\n"
        f"{_truefalse_answer('true', 100 if is_true else 0)}\n"
        f"{_truefalse_answer('false', 0 if is_true else 100)}\n"
        "  </question>"
    )


def _export_gapselect(name: str, content: str, correct_answer: Any, explanation: str) -> str:
    answers = _answer_texts(correct_answer) or [_plain(correct_answer).strip() or ""]
    gap_content = _plain(content)
    if "_____" in gap_content:
        gap_content = gap_content.replace("_____", "[[1]]", 1)
    elif "[[1]]" not in gap_content:
        gap_content = f"{gap_content} [[1]]"
    options_xml = "\n".join(
        "    <selectoption>\n"
        f"      <text>{_xml_text(answer)}</text>\n"
        "      <group>1</group>\n"
        "    </selectoption>"
        for answer in answers
        if answer
    )
    header = _common_header(name=name, content=gap_content, general_feedback=explanation)
    return (
        '  <question type="gapselect">\n'
        f"{header}\n"
        "    <shuffleanswers>0</shuffleanswers>\n"
        f"{_standard_feedbacks()}\n"
        f"{options_xml}\n"
        "  </question>"
    )


def _export_matching(
    name: str,
    content: str,
    pairs: list[tuple[str, str]],
    explanation: str,
    *,
    default_grade: str | None = None,
) -> str:
    grade = default_grade or f"{float(max(len(pairs), 1)):.7f}"
    subquestions = "\n".join(
        '    <subquestion format="html">\n'
        f"      <text>{_cdata_html(left)}</text>\n"
        "      <answer>\n"
        f"        <text>{_xml_text(right)}</text>\n"
        "      </answer>\n"
        "    </subquestion>"
        for left, right in pairs
    )
    header = _common_header(
        name=name,
        content=content,
        general_feedback=explanation,
        default_grade=grade,
    )
    return (
        '  <question type="matching">\n'
        f"{header}\n"
        "    <shuffleanswers>true</shuffleanswers>\n"
        f"{_standard_feedbacks()}\n"
        f"{subquestions}\n"
        "  </question>"
    )


def _export_multichoice(
    name: str,
    content: str,
    options: dict,
    correct_answer: Any,
    explanation: str,
    *,
    multiple: bool,
) -> str:
    correct_keys = set(_answer_keys(correct_answer))
    if multiple and not correct_keys:
        multiple = False
    correct_fraction = round(100 / len(correct_keys), 7) if multiple and correct_keys else 100
    answers = "\n".join(
        _html_answer(
            value,
            correct_fraction if str(key).strip().upper() in correct_keys else 0,
        )
        for key, value in options.items()
    )
    header = _common_header(name=name, content=content, general_feedback=explanation)
    return (
        '  <question type="multichoice">\n'
        f"{header}\n"
        f"    <single>{'false' if multiple else 'true'}</single>\n"
        "    <shuffleanswers>true</shuffleanswers>\n"
        "    <answernumbering>abc</answernumbering>\n"
        "    <showstandardinstruction>1</showstandardinstruction>\n"
        f"{_standard_feedbacks()}\n"
        f"{answers}\n"
        "  </question>"
    )


def _ghep_cot_pairs(options: dict, correct_answer: Any) -> list[tuple[str, str]]:
    pairs = re.findall(r"([A-Za-z0-9]+)\s*-\s*([A-Za-z0-9]+)", _plain(correct_answer))
    return [
        (_option_text(options, left), _option_text(options, right))
        for left, right in pairs
    ]


def _sap_xep_pairs(options: dict, correct_answer: Any) -> list[tuple[str, str]]:
    keys = [item.strip() for item in _plain(correct_answer).split(",") if item.strip()]
    if not keys:
        keys = sorted(options.keys(), key=lambda item: str(item))
    return [(f"Bước {index}", _option_text(options, key)) for index, key in enumerate(keys, start=1)]


def build_moodle_xml_question(question: dict, version: dict) -> str:
    question_data = version.get("question_data") or {}
    options = question_data.get("options")
    correct_answer = question_data.get("correct_answer")
    explanation = _plain(question_data.get("explanation"))
    qtype = _question_type(version)
    name = _plain(question.get("question_code")) or "Câu hỏi"
    content = _plain(version.get("content"))

    if qtype == "dung_sai":
        return _export_truefalse(name, content, correct_answer, explanation)

    if qtype == "dien_khuyet":
        return _export_gapselect(name, content, correct_answer, explanation)

    if qtype == "ghep_cot" and isinstance(options, dict):
        pairs = _ghep_cot_pairs(options, correct_answer)
        if pairs:
            return _export_matching(name, content, pairs, explanation)

    if qtype == "sap_xep" and isinstance(options, dict):
        pairs = _sap_xep_pairs(options, correct_answer)
        if pairs:
            return _export_matching(name, content, pairs, explanation)

    if isinstance(options, dict) and options:
        multiple = qtype == "nhieu_lua_chon"
        return _export_multichoice(
            name,
            content,
            options,
            correct_answer,
            explanation,
            multiple=multiple,
        )

    # Fallback: treat as single gapselect blank.
    return _export_gapselect(name, content, correct_answer, explanation)


def build_moodle_xml(
    question: dict,
    version: dict,
    *,
    category: str | None = None,
) -> str:
    parts = ['<?xml version="1.0" encoding="UTF-8"?>', "<quiz>"]
    if category:
        parts.append(_category_question(category))
    parts.append(build_moodle_xml_question(question, version))
    parts.append("</quiz>")
    return "\n".join(parts) + "\n"


def build_moodle_xml_quiz(
    items: list[tuple[dict, dict]],
    *,
    category: str | None = None,
) -> str:
    parts = ['<?xml version="1.0" encoding="UTF-8"?>', "<quiz>"]
    if category:
        parts.append(_category_question(category))
    for question, version in items:
        parts.append(build_moodle_xml_question(question, version))
    parts.append("</quiz>")
    return "\n".join(parts) + "\n"
