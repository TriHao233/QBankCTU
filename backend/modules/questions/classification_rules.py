"""Question classification rules: primary CLO and Bloom bounds (docs/LUONG_NGHIEP_VU_VA_PHAN_QUYEN_V2.md, mục 5.2-5.7)."""

from __future__ import annotations

__all__ = [
    "BLOCKING_FLAG_LABELS",
    "BLOOM_CODE_BY_LEVEL",
    "BLOOM_RANGE_BY_TYPE",
    "CLO_ACTIVE_STATUS",
    "GENERATIVE_CLO_TYPES",
    "allowed_bloom_levels",
    "bloom_level_from_code",
    "clo_selectable",
    "ensure_bloom_allowed",
    "normalize_question_type",
    "primary_clo_id",
]

# Mức Bloom cho phép theo dạng câu (mục 5.3).
BLOOM_RANGE_BY_TYPE = {
    "TRAC_NGHIEM": (1, 5),
    "NHIEU_LUA_CHON": (1, 5),
    "DUNG_SAI": (1, 3),
    "DIEN_KHUYET": (1, 3),
    "SAP_XEP": (1, 3),
    "GHEP_COT": (1, 2),
    "TINH_HUONG": (3, 6),
}
BLOOM_CODE_BY_LEVEL = {
    1: "1_nho",
    2: "2_hieu",
    3: "3_van_dung",
    4: "4_phan_tich",
    5: "5_danh_gia",
    6: "6_sang_tao",
}
_QUESTION_TYPE_ALIASES = {
    "mcq": "TRAC_NGHIEM",
    "trac_nghiem": "TRAC_NGHIEM",
    "multi": "NHIEU_LUA_CHON",
    "nhieu_lua_chon": "NHIEU_LUA_CHON",
    "tf": "DUNG_SAI",
    "dung_sai": "DUNG_SAI",
    "fill": "DIEN_KHUYET",
    "dien_khuyet": "DIEN_KHUYET",
    "match": "GHEP_COT",
    "ghep_cot": "GHEP_COT",
    "order": "SAP_XEP",
    "sap_xep": "SAP_XEP",
    "scenario": "TINH_HUONG",
    "tinh_huong": "TINH_HUONG",
}
GENERATIVE_CLO_TYPES = {"KIEN_THUC", "KY_NANG"}
CLO_ACTIVE_STATUS = "HIEU_LUC"
# Cờ chặn gửi/duyệt cho đến khi tác giả xử lý (mục 19.2).
BLOCKING_FLAG_LABELS = {
    "BLOOM_ABOVE_CLO": "Bloom vượt CLO",
    "CLO_INACTIVE": "CLO đã ngưng",
    "SOURCE_ARCHIVED": "Nguồn đã lưu trữ",
}


def normalize_question_type(question_type: str | None) -> str:
    raw = str(question_type or "").strip()
    if not raw:
        return ""
    aliased = _QUESTION_TYPE_ALIASES.get(raw.lower())
    if aliased:
        return aliased
    return raw.upper()


def bloom_level_from_code(bloom_code: str | int | None) -> int | None:
    if bloom_code is None or bloom_code == "":
        return None
    if isinstance(bloom_code, int):
        return bloom_code if 1 <= bloom_code <= 6 else None
    text = str(bloom_code).strip().lower()
    if text.isdigit():
        level = int(text)
        return level if 1 <= level <= 6 else None
    prefix = text.split("_", 1)[0]
    if prefix.isdigit():
        level = int(prefix)
        return level if 1 <= level <= 6 else None
    return None


def allowed_bloom_levels(question_type: str | None, bloom_target: int | None = None) -> list[int]:
    """Intersection of the question type's range and 1..bloom_target of the primary CLO."""
    normalized = normalize_question_type(question_type)
    low, high = BLOOM_RANGE_BY_TYPE.get(normalized, (1, 6))
    if bloom_target:
        high = min(high, int(bloom_target))
    return list(range(low, high + 1))


def ensure_bloom_allowed(question_type: str | None, bloom_level: int | None, bloom_target: int | None) -> None:
    normalized = normalize_question_type(question_type)
    allowed = allowed_bloom_levels(normalized, bloom_target)
    if not allowed:
        raise ValueError(
            f"Dạng câu {normalized or question_type} không dùng được cho CLO có Bloom mục tiêu {bloom_target}"
        )
    if bloom_level is not None and int(bloom_level) not in allowed:
        raise ValueError(
            f"Mức Bloom {bloom_level} không hợp lệ; cho phép {allowed[0]}–{allowed[-1]} "
            "theo dạng câu và Bloom mục tiêu của CLO chính"
        )


def clo_selectable(outcome: dict) -> bool:
    """Only active Knowledge/Skill CLOs can be attached to questions or used for generation."""
    clo_type = outcome.get("clo_type") or "KIEN_THUC"
    status = outcome.get("status") or CLO_ACTIVE_STATUS
    return clo_type in GENERATIVE_CLO_TYPES and status == CLO_ACTIVE_STATUS and outcome.get("is_active", True)


def primary_clo_id(question: dict, version: dict):
    if question.get("primary_clo_id"):
        return question["primary_clo_id"]
    clos = version.get("clos") or []
    primary = next((item for item in clos if isinstance(item, dict) and item.get("is_primary")), None)
    if primary is None and clos:
        primary = clos[0] if isinstance(clos[0], dict) else {"id": clos[0]}
    return (primary or {}).get("id")
