"""AI evaluation policies (nghiệp vụ V2 mục 11.2).

Policy A scores AI-generated questions against their source excerpt; policy B scores
manual/imported questions without the source criteria. Both pass only when the weighted
total reaches the pass threshold and every floored criterion reaches its floor.
"""

from __future__ import annotations

from typing import Iterable

POLICY_A = "A"
POLICY_B = "B"
POLICY_WEIGHTS = {
    POLICY_A: {
        "faithfulness": 0.25,
        "contextual_relevancy": 0.15,
        "answer_correctness": 0.25,
        "answer_relevancy": 0.10,
        "bloom_alignment": 0.125,
        "clo_alignment": 0.125,
    },
    POLICY_B: {
        "answer_correctness": 0.40,
        "answer_relevancy": 0.20,
        "bloom_alignment": 0.20,
        "clo_alignment": 0.20,
    },
}
POLICY_FLOORS = {
    POLICY_A: {"faithfulness": 0.50, "answer_correctness": 0.50},
    POLICY_B: {"answer_correctness": 0.50},
}
PASS_MIN = 0.65
GREEN_MIN = 0.75

__all__ = [
    "GREEN_MIN",
    "PASS_MIN",
    "POLICY_A",
    "POLICY_B",
    "POLICY_FLOORS",
    "POLICY_WEIGHTS",
    "policy_code_for_origin",
    "policy_verdict",
]


def policy_code_for_origin(origin: str | None) -> str:
    return POLICY_A if str(origin or "").upper() == "AI" else POLICY_B


def policy_verdict(
    scores: dict,
    policy_code: str,
    *,
    not_applicable: Iterable[str] = (),
    pass_min: float = PASS_MIN,
    green_min: float = GREEN_MIN,
) -> dict:
    """Weighted total, floors and per-criterion conclusions; color always matches the verdict."""
    skipped = set(not_applicable)
    configured = {key: value for key, value in POLICY_WEIGHTS[policy_code].items() if key not in skipped}
    total = sum(configured.values())
    weights = {key: value / total for key, value in configured.items()} if total else configured
    missing = [key for key in weights if scores.get(key) is None]
    if missing:
        raise ValueError("Thiếu điểm tiêu chí đánh giá: " + ", ".join(missing))
    overall = round(sum(float(scores[key]) * weight for key, weight in weights.items()), 4)
    below_floor = sorted(
        key for key, floor in POLICY_FLOORS[policy_code].items()
        if key in weights and float(scores[key]) < floor
    )
    passed = overall >= pass_min and not below_floor
    return {
        "policy_code": policy_code,
        "weights": weights,
        "overall": overall,
        "passed": passed,
        "color": "RED" if not passed else "GREEN" if overall >= green_min else "YELLOW",
        "below_floor": below_floor,
        "criteria": {
            key: "PASS" if float(scores[key]) >= pass_min and key not in below_floor else "FAIL"
            for key in weights
        },
    }
