"""Gold-dataset checks and acceptance metrics for evaluator versions (V2 mục 11.4–11.5).

Positive class is "Không đạt" (FAIL): the metric that matters most is how many
expert-failed questions the AI evaluator also fails.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from statistics import mean

__all__ = [
    "INJECTED_ERROR_TYPES",
    "acceptance",
    "benchmark_metrics",
    "cohen_kappa",
    "compare_versions",
    "dataset_report",
    "gold_record_hash",
    "merge_results",
    "spearman",
    "validate_gold_record",
    "wilson_interval",
]

LABELS = {"PASS", "FAIL"}
AI_LABELS = LABELS | {"ERROR"}
POLICIES = {"A", "B"}
SPLITS = {"dev", "test"}
INJECTED_ERROR_TYPES = {
    "SAI_DAP_AN", "KHONG_BAM_NGUON", "SAI_BLOOM", "SAI_CLO", "NHIEU_LO_DAP_AN", "MO_HO",
}

MIN_FAIL = 246
MIN_PASS = 246
MIN_POLICY = {"A": 350, "B": 150}
MIN_PER_ERROR_TYPE = 30
MIN_PER_CELL = 5
MIN_AGREEMENT = 0.60
NON_INFERIORITY_MARGIN = -0.03
COMPARED_METRICS = ("kappa", "recall_fail", "f1_fail", "specificity")


def gold_record_hash(record: dict) -> str:
    body = {key: value for key, value in record.items() if key != "sha256"}
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float] | None:
    if total <= 0:
        return None
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def cohen_kappa(first: list[str], second: list[str]) -> float | None:
    if not first or len(first) != len(second):
        return None
    n = len(first)
    observed = sum(a == b for a, b in zip(first, second)) / n
    left, right = Counter(first), Counter(second)
    expected = sum(left[label] * right[label] for label in set(left) | set(right)) / (n * n)
    if expected >= 1:
        return 1.0 if observed >= 1 else None
    return (observed - expected) / (1 - expected)


def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
            end += 1
        for position in range(start, end + 1):
            ranks[order[position]] = (start + end) / 2 + 1
        start = end + 1
    return ranks


def spearman(first: list[float], second: list[float]) -> float | None:
    if len(first) < 3 or len(first) != len(second):
        return None
    left, right = _ranks(first), _ranks(second)
    left_mean, right_mean = mean(left), mean(right)
    covariance = sum((a - left_mean) * (b - right_mean) for a, b in zip(left, right))
    spread = math.sqrt(sum((a - left_mean) ** 2 for a in left) * sum((b - right_mean) ** 2 for b in right))
    return covariance / spread if spread else None


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _classification(pairs: list[tuple[str, str]]) -> dict:
    tp = sum(expert == "FAIL" and ai == "FAIL" for expert, ai in pairs)
    fn = sum(expert == "FAIL" and ai == "PASS" for expert, ai in pairs)
    fp = sum(expert == "PASS" and ai == "FAIL" for expert, ai in pairs)
    tn = sum(expert == "PASS" and ai == "PASS" for expert, ai in pairs)
    recall = _ratio(tp, tp + fn)
    precision = _ratio(tp, tp + fp)
    f1 = (2 * precision * recall / (precision + recall)) if precision and recall else (
        0.0 if precision is not None and recall is not None else None
    )
    return {
        "kappa": cohen_kappa([expert for expert, _ in pairs], [ai for _, ai in pairs]),
        "recall_fail": recall,
        "precision_fail": precision,
        "f1_fail": f1,
        "specificity": _ratio(tn, tn + fp),
        "confusion": {"tp": tp, "fn": fn, "fp": fp, "tn": tn},
    }


def benchmark_metrics(items: list[dict], *, by_policy: bool = True) -> dict:
    """Metrics for merged items: expert_label/ai_label, optional scores, error type, runs, duration."""
    total = len(items)
    errors = sum(item.get("ai_label") == "ERROR" for item in items)
    valid = [item for item in items if item.get("ai_label") in LABELS]
    result = {
        "n": total,
        "error_rate": _ratio(errors, total),
        **_classification([(item["expert_label"], item["ai_label"]) for item in valid]),
    }
    confusion = result["confusion"]
    interval = wilson_interval(confusion["tp"], confusion["tp"] + confusion["fn"])
    result["recall_fail_ci"] = list(interval) if interval else None

    criteria: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for item in valid:
        expert_scores, ai_scores = item.get("expert_scores") or {}, item.get("ai_scores") or {}
        for key, expert_value in expert_scores.items():
            if expert_value is not None and ai_scores.get(key) is not None:
                criteria[key].append((float(ai_scores[key]), float(expert_value)))
    result["criteria"] = {
        key: {
            "n": len(values),
            "spearman": spearman([ai for ai, _ in values], [expert for _, expert in values]),
            "mae": mean(abs(ai - expert) for ai, expert in values),
        }
        for key, values in sorted(criteria.items())
    }

    detection = {}
    for error_type in sorted({item.get("error_type") for item in items if item.get("error_type")}):
        typed = [item for item in items if item.get("error_type") == error_type]
        caught = sum(item.get("ai_label") == "FAIL" for item in typed)
        interval = wilson_interval(caught, len(typed))
        detection[error_type] = {"n": len(typed), "rate": caught / len(typed), "ci": list(interval)}
    result["detection_by_error_type"] = detection

    repeated = [item["runs"] for item in items if len(item.get("runs") or []) >= 2]
    result["repeatability"] = _ratio(sum(len(set(runs)) == 1 for runs in repeated), len(repeated))
    durations = [item["duration_ms"] for item in items if item.get("duration_ms") is not None]
    result["mean_duration_ms"] = mean(durations) if durations else None

    if by_policy:
        result["by_policy"] = {
            policy: benchmark_metrics([item for item in items if item.get("policy") == policy], by_policy=False)
            for policy in sorted({item.get("policy") for item in items if item.get("policy")})
        }
    return result


def _mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def compare_versions(candidate: list[dict], baseline: list[dict], *, iterations: int = 1000, seed: int = 0) -> dict:
    """Paired comparison on the same questions: McNemar + bootstrap CI of metric differences."""
    baseline_by_id = {item["id"]: item for item in baseline}
    pairs = [
        (item, baseline_by_id[item["id"]])
        for item in candidate
        if item["id"] in baseline_by_id
        and item.get("ai_label") in LABELS and baseline_by_id[item["id"]].get("ai_label") in LABELS
    ]
    candidate_only = sum(
        new["ai_label"] == new["expert_label"] and old["ai_label"] != old["expert_label"] for new, old in pairs
    )
    baseline_only = sum(
        old["ai_label"] == old["expert_label"] and new["ai_label"] != new["expert_label"] for new, old in pairs
    )

    def differences(sample):
        new = _classification([(item["expert_label"], item["ai_label"]) for item, _ in sample])
        old = _classification([(item["expert_label"], item["ai_label"]) for _, item in sample])
        return {
            key: new[key] - old[key] if new[key] is not None and old[key] is not None else None
            for key in COMPARED_METRICS
        }

    rng = random.Random(seed)
    samples: dict[str, list[float]] = defaultdict(list)
    for _ in range(iterations if pairs else 0):
        drawn = [pairs[rng.randrange(len(pairs))] for _ in pairs]
        for key, value in differences(drawn).items():
            if value is not None:
                samples[key].append(value)

    point = differences(pairs) if pairs else dict.fromkeys(COMPARED_METRICS)
    metrics = {}
    for key in COMPARED_METRICS:
        values = sorted(samples.get(key) or [])
        ci = [values[int(0.025 * (len(values) - 1))], values[int(0.975 * (len(values) - 1))]] if values else None
        metrics[key] = {
            "difference": point[key],
            "ci": ci,
            "non_inferior": bool(ci and ci[0] >= NON_INFERIORITY_MARGIN),
            "better": bool(ci and ci[0] > 0),
        }
    return {
        "paired_n": len(pairs),
        "iterations": iterations,
        "seed": seed,
        "mcnemar": {
            "candidate_only_correct": candidate_only,
            "baseline_only_correct": baseline_only,
            "p_value": _mcnemar_exact(candidate_only, baseline_only),
        },
        "metrics": metrics,
    }


def _check(key: str, label: str, passed: bool, value=None, required=None) -> dict:
    return {"key": key, "label": label, "passed": bool(passed), "value": value, "required": required}


def acceptance(
    metrics: dict,
    *,
    dataset_ready: bool,
    comparison: dict | None = None,
    baseline_metrics: dict | None = None,
) -> dict:
    """Apply the V2 acceptance table; every check must pass before activation."""
    kappa, recall = metrics.get("kappa"), metrics.get("recall_fail")
    recall_ci = metrics.get("recall_fail_ci") or [None, None]
    checks = [
        _check("dataset_ready", "Tập dữ liệu vàng đủ điều kiện (cỡ mẫu, đồng thuận)", dataset_ready),
        _check("kappa", "Cohen's κ AI–chuyên gia ≥ 0,60", kappa is not None and kappa >= 0.60, kappa, 0.60),
        _check("recall_fail", "Recall lớp Không đạt ≥ 0,80", recall is not None and recall >= 0.80, recall, 0.80),
        _check("recall_fail_lower", "Cận dưới KTC 95% của recall ≥ 0,75",
               recall_ci[0] is not None and recall_ci[0] >= 0.75, recall_ci[0], 0.75),
        _check("error_rate", "Tỷ lệ ERROR / sai JSON ≤ 2%",
               metrics.get("error_rate") is not None and metrics["error_rate"] <= 0.02, metrics.get("error_rate"), 0.02),
        _check("repeatability", "Độ lặp lại (3 lần, temperature 0) ≥ 95%",
               metrics.get("repeatability") is not None and metrics["repeatability"] >= 0.95,
               metrics.get("repeatability"), 0.95),
    ]
    criteria = metrics.get("criteria") or {}
    checks.append(_check("criteria_present", "Có điểm theo tiêu chí để tính Spearman/MAE", bool(criteria)))
    for key, values in criteria.items():
        rho = values.get("spearman")
        checks.append(_check(f"spearman:{key}", f"Spearman ρ tiêu chí {key} ≥ 0,50",
                             rho is not None and rho >= 0.50, rho, 0.50))
    for error_type, values in (metrics.get("detection_by_error_type") or {}).items():
        checks.append(_check(f"detection:{error_type}", f"Tỷ lệ phát hiện lỗi cài {error_type} ≥ 0,60",
                             values["rate"] >= 0.60, values["rate"], 0.60))

    if baseline_metrics is not None:
        compared = (comparison or {}).get("metrics") or {}
        for key in COMPARED_METRICS:
            entry = compared.get(key) or {}
            checks.append(_check(f"non_inferior:{key}", f"{key} không kém phiên bản đang dùng (cận dưới ≥ −0,03)",
                                 entry.get("non_inferior", False), (entry.get("ci") or [None])[0],
                                 NON_INFERIORITY_MARGIN))
        old_criteria = baseline_metrics.get("criteria") or {}
        for key, values in criteria.items():
            old = old_criteria.get(key)
            if not old:
                continue
            if values.get("spearman") is not None and old.get("spearman") is not None:
                drop = old["spearman"] - values["spearman"]
                checks.append(_check(f"spearman_drop:{key}", f"Spearman ρ tiêu chí {key} không giảm > 0,05",
                                     drop <= 0.05, drop, 0.05))
            increase = values["mae"] - old["mae"]
            checks.append(_check(f"mae_increase:{key}", f"MAE tiêu chí {key} không tăng > 0,02",
                                 increase <= 0.02, increase, 0.02))
    return {"accepted": all(item["passed"] for item in checks), "checks": checks}


def validate_gold_record(record: dict) -> list[str]:
    """Problems with one gold record; an empty list means the record is usable."""
    problems = []
    for field in ("id", "dataset_version", "split", "policy", "question", "annotations", "final_label", "sha256"):
        if record.get(field) in (None, "", []):
            problems.append(f"thiếu {field}")
    if problems:
        return problems
    if record["split"] not in SPLITS:
        problems.append("split phải là dev hoặc test")
    if record["policy"] not in POLICIES:
        problems.append("policy phải là A hoặc B")
    if record["final_label"] not in LABELS:
        problems.append("final_label phải là PASS hoặc FAIL")
    error_type = record.get("injected_error_type")
    if error_type and error_type not in INJECTED_ERROR_TYPES:
        problems.append(f"injected_error_type không hợp lệ: {error_type}")
    if error_type and record["final_label"] != "FAIL":
        problems.append("câu cài lỗi phải có nhãn FAIL")
    annotations = record["annotations"]
    annotators = [item.get("annotator_id") for item in annotations]
    if len(set(annotators)) < 2 or None in annotators:
        problems.append("cần ít nhất 2 người gán nhãn độc lập")
    if any(item.get("is_author") for item in annotations):
        problems.append("người gán nhãn không được là tác giả câu hỏi")
    if any(item.get("saw_ai_score") for item in annotations):
        problems.append("người gán nhãn không được thấy điểm AI")
    labels = [item.get("label") for item in annotations]
    if any(label not in LABELS for label in labels):
        problems.append("nhãn của người gán nhãn phải là PASS hoặc FAIL")
    elif len(set(labels)) > 1:
        adjudicator = record.get("adjudicated_by")
        if not adjudicator or adjudicator in annotators:
            problems.append("nhãn bất đồng cần người thứ ba phân xử (adjudicated_by)")
    elif record["final_label"] != labels[0]:
        problems.append("final_label khác nhãn đồng thuận")
    if record["sha256"] != gold_record_hash(record):
        problems.append("sha256 không khớp nội dung bản ghi")
    return problems


def dataset_report(records: list[dict], *, split: str = "test") -> dict:
    """Size, balance and agreement checks for a frozen gold split."""
    selected = [record for record in records if record.get("split") == split]
    invalid = {record.get("id"): problems for record in selected if (problems := validate_gold_record(record))}
    usable = [record for record in selected if record.get("id") not in invalid]
    labels = Counter(record["final_label"] for record in usable)
    policies = Counter(record["policy"] for record in usable)
    error_types = Counter(record["injected_error_type"] for record in usable if record.get("injected_error_type"))
    first = [record["annotations"][0]["label"] for record in usable]
    second = [record["annotations"][1]["label"] for record in usable]
    agreement = cohen_kappa(first, second)
    cells = Counter(
        (
            (record["question"] or {}).get("assessment_type"),
            (record["question"] or {}).get("bloom_level"),
            (record["question"] or {}).get("primary_clo"),
        )
        for record in usable
    )
    checks = [
        _check("valid_records", "Mọi bản ghi hợp lệ", not invalid, len(invalid), 0),
        _check("fail_count", f"≥ {MIN_FAIL} câu Không đạt", labels["FAIL"] >= MIN_FAIL, labels["FAIL"], MIN_FAIL),
        _check("pass_count", f"≥ {MIN_PASS} câu Đạt", labels["PASS"] >= MIN_PASS, labels["PASS"], MIN_PASS),
        *[
            _check(f"policy:{policy}", f"Chính sách {policy} ≥ {minimum} câu",
                   policies[policy] >= minimum, policies[policy], minimum)
            for policy, minimum in MIN_POLICY.items()
        ],
        *[
            _check(f"error_type:{error_type}", f"Lỗi cài {error_type} ≥ {MIN_PER_ERROR_TYPE} câu",
                   error_types[error_type] >= MIN_PER_ERROR_TYPE, error_types[error_type], MIN_PER_ERROR_TYPE)
            for error_type in sorted(INJECTED_ERROR_TYPES)
        ],
        _check("annotator_agreement", "Đồng thuận người gán nhãn κ ≥ 0,60",
               agreement is not None and agreement >= MIN_AGREEMENT, agreement, MIN_AGREEMENT),
    ]
    return {
        "split": split,
        "n": len(selected),
        "dataset_versions": sorted({str(record.get("dataset_version")) for record in selected}),
        "dataset_sha256": hashlib.sha256(
            "".join(sorted(str(record.get("sha256")) for record in selected)).encode("utf-8")
        ).hexdigest(),
        "invalid_records": invalid,
        "sparse_cells": [
            {"assessment_type": cell[0], "bloom_level": cell[1], "primary_clo": cell[2], "n": count}
            for cell, count in sorted(cells.items(), key=lambda entry: str(entry[0])) if count < MIN_PER_CELL
        ],
        "checks": checks,
        "ready": all(item["passed"] for item in checks),
    }


def merge_results(gold: list[dict], results: list[dict]) -> list[dict]:
    """Join AI results to gold records by id; expert scores are the annotators' mean per criterion."""
    by_id = {record["id"]: record for record in gold}
    merged = []
    for result in results:
        record = by_id.get(result.get("id"))
        if record is None:
            continue
        label = result.get("ai_label")
        if label not in AI_LABELS:
            label = "ERROR"
        expert_scores: dict[str, list[float]] = defaultdict(list)
        for annotation in record["annotations"]:
            for key, value in (annotation.get("scores") or {}).items():
                if value is not None:
                    expert_scores[key].append(float(value))
        merged.append({
            "id": record["id"],
            "policy": record["policy"],
            "expert_label": record["final_label"],
            "expert_scores": {key: mean(values) for key, values in expert_scores.items()},
            "error_type": record.get("injected_error_type"),
            "ai_label": label,
            "ai_scores": result.get("ai_scores") or {},
            "runs": result.get("runs") or [],
            "duration_ms": result.get("duration_ms"),
        })
    return merged
