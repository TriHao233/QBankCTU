"""Conservative subject-local duplicate decisions, independent of candidate retrieval scores."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any, Literal

from rapidfuzz.fuzz import token_sort_ratio

Decision = Literal["DUPLICATE", "DISTINCT", "REVIEW"]
RESPONSE_KEYS = (
    "question_type", "stimulus", "correct_boolean", "scoring_policy", "min_correct_policy",
    "interaction_mode", "accepted_answers", "normalization_policy", "word_bank", "left_items",
    "right_items", "correct_pairs", "allow_reuse", "items", "correct_order", "accepted_permutations",
    "precedence_constraints", "response_interaction", "score_weight", "shuffle_locked",
)


def canonical_pair(payload: dict[str, Any]) -> dict[str, Any]:
    """Bind choice text to its key before sorting. Preserve punctuation, units and code."""
    fields = {k: payload[k] for k in RESPONSE_KEYS if k in payload and payload[k] is not None}
    if payload.get("options"):
        keys = set(payload.get("correct_option_ids", [])) | {payload.get("correct_option_id")}
        fields["choices"] = sorted([[o["text"], o["option_id"] in keys] for o in payload["options"]])
    return {
        "stem": unicodedata.normalize("NFC", payload["stem"]).strip(),
        "response": fields,
        "bloom": payload.get("generated_bloom_level"),
        "dimension": payload.get("knowledge_dimension"),
        "clo": payload.get("proposed_clo_id") or payload.get("requested_clo_id"),
    }


def encode_pair(payload: dict[str, Any]) -> str:
    return json.dumps(canonical_pair(payload), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def fingerprint(item: dict[str, Any]) -> str:
    data = [item["stem"], item["response"]]
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _intent(stem: str) -> tuple[str, str]:
    s = re.sub(r"\s+", " ", stem).strip().rstrip("?.").strip()
    patterns = (
        ("definition", r"(?i:(?:what is|define|(?:give|state) (?:the |a )?definition of|(?:hãy )?định nghĩa) )(.+)"),
        ("definition", r"(.+?)(?i: là gì)"),
        ("condition", r"(?i:khi nào )(.+)"),
        ("condition", r"(.+?)(?i: khi nào)"),
        ("expansion", r"(?i:what does )(.+?)(?i: stand for)"),
        ("expansion", r"(?i:expand (?:the )?(?:abbreviation |acronym )?)(.+)"),
    )
    for kind, pattern in patterns:
        match = re.fullmatch(pattern, s)
        if match:
            return kind, re.sub(r"^(?:a|an|the) ", "", match.group(1), flags=re.I).strip().casefold()
    return "literal", s.casefold()


def verify_pair(a: dict[str, Any], b: dict[str, Any], *, cosine: float = -1,
                fuzzy_threshold: float = 90, cosine_threshold: float = .88) -> Decision:
    x, y = a["stem"], b["stem"]
    if fingerprint(a) == fingerprint(b):
        return "DUPLICATE"
    # Case differences in code, formulae and units can change meaning.
    protected = r"[\d+<>=*/^\x60_{}\[\]]"
    if _intent(x) == _intent(y):
        if (re.search(protected, x + y) and x != y) or any(
                a[k] != b[k] for k in ("response", "bloom", "dimension")):
            return "REVIEW"
        return "DUPLICATE"
    if cosine < cosine_threshold and token_sort_ratio(x.casefold(), y.casefold()) < fuzzy_threshold:
        return "DISTINCT"

    def polarity(s: str) -> tuple[str, int]:
        return re.subn(r"\b(?:not|never|không|chưa)\b\s*", "", s.casefold())

    left, right = polarity(x), polarity(y)
    if left[0] == right[0] and abs(left[1] - right[1]) == 1:
        return "DISTINCT"
    if re.sub(r"\d+", "#", x) == re.sub(r"\d+", "#", y) and re.findall(r"\d+", x) != re.findall(r"\d+", y):
        return "DISTINCT"
    return "REVIEW"


def check_pool(payload: dict[str, Any], pool: tuple[str, ...]) -> Decision:
    current = canonical_pair(payload)
    decision: Decision = "DISTINCT"
    for raw in pool:
        if raw.startswith('{"bloom":'):
            result = verify_pair(current, json.loads(raw))
        else:
            result = verify_pair(canonical_pair({"stem": payload["stem"]}), canonical_pair({"stem": raw}))
        if result == "DUPLICATE":
            return result
        if result == "REVIEW":
            decision = result
    return decision
