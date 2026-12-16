"""Review checklist and decision rules (docs/LUONG_NGHIEP_VU_VA_PHAN_QUYEN_V2.md, mục 10.3–10.4)."""

from __future__ import annotations

__all__ = [
    "CHECKLIST_ITEMS",
    "CHOICE_QUESTION_TYPES",
    "MIN_REJECTION_REASON_CHARS",
    "REJECTION_TYPES",
    "checklist_ai_criteria",
    "missing_checklist_items",
    "required_checklist_keys",
]

# Loại lỗi bắt buộc khi từ chối (REJECTED là trạng thái kết thúc).
REJECTION_TYPES = {
    "SAI_CHUYEN_MON": "Sai chuyên môn",
    "SAI_DAP_AN": "Sai đáp án",
    "KHONG_BAM_NGUON": "Không bám nguồn",
    "SAI_CLO_BLOOM": "Sai CLO/Bloom",
    "TRUNG_LAP": "Trùng lặp",
    "KHAC": "Khác",
}
MIN_REJECTION_REASON_CHARS = 10

CHOICE_QUESTION_TYPES = {"TRAC_NGHIEM", "NHIEU_LUA_CHON"}

# key, nhãn, tiêu chí AI tương ứng, khi nào bắt buộc
# ("ALWAYS" | "AI_GENERATED" | "CHOICE" | "OPTIONAL").
CHECKLIST_ITEMS = (
    ("content_accuracy", "Nội dung đúng chuyên môn, bám tài liệu nguồn / ghi chú nguồn", "faithfulness", "ALWAYS"),
    ("source_relevance", "Đoạn nguồn trích dẫn phù hợp chủ đề câu hỏi", "contextual_relevancy", "AI_GENERATED"),
    ("answer_correct", "Đáp án đúng và duy nhất (hoặc đúng tập đáp án)", "answer_correctness", "ALWAYS"),
    ("answer_focus", "Đáp án trả lời đúng trọng tâm câu hỏi", "answer_relevancy", "ALWAYS"),
    ("bloom_match", "Đúng mức Bloom đã gắn", "bloom_alignment", "ALWAYS"),
    ("clo_match", "Đúng CLO chính đã gắn", "clo_alignment", "ALWAYS"),
    ("distractors", "Phương án nhiễu hợp lý, không lộ đáp án", None, "CHOICE"),
    ("language", "Diễn đạt rõ ràng, đúng chính tả tiếng Việt", None, "ALWAYS"),
    ("difficulty", "Độ khó phù hợp", None, "OPTIONAL"),
)


def required_checklist_keys(*, question_type: str | None, ai_generated: bool) -> list[str]:
    keys = []
    for key, _label, _criterion, rule in CHECKLIST_ITEMS:
        if rule == "ALWAYS":
            keys.append(key)
        elif rule == "AI_GENERATED" and ai_generated:
            keys.append(key)
        elif rule == "CHOICE" and str(question_type or "").upper() in CHOICE_QUESTION_TYPES:
            keys.append(key)
    return keys


def missing_checklist_items(checklist: list[dict], required: list[str]) -> list[str]:
    """Labels of required items not marked as passed."""
    passed = {item.get("key") for item in checklist or [] if item.get("passed") is True}
    labels = {key: label for key, label, _criterion, _rule in CHECKLIST_ITEMS}
    return [labels[key] for key in required if key not in passed]


def checklist_ai_criteria() -> dict[str, str]:
    """Checklist key -> AI criterion, used for per-criterion override rates."""
    return {key: criterion for key, _label, criterion, _rule in CHECKLIST_ITEMS if criterion}
