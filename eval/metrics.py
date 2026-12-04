"""Task-specific and operational evaluation metrics."""

import statistics
from typing import Any


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 3)
    position = (len(ordered) - 1) * p
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return round(
        ordered[lower] + fraction * (ordered[upper] - ordered[lower]), 3
    )


def safe_rate(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator else 0.0


def norm(value: Any) -> str:
    return " ".join(str(value or "").casefold().split())


def token_f1(expected: Any, actual: Any) -> float:
    """Simple token-overlap F1 for descriptive text, not semantic similarity."""
    expected_tokens = set(norm(expected).split())
    actual_tokens = set(norm(actual).split())
    if not expected_tokens and not actual_tokens:
        return 1.0
    if not expected_tokens or not actual_tokens:
        return 0.0
    overlap = len(expected_tokens & actual_tokens)
    precision = overlap / len(actual_tokens)
    recall = overlap / len(expected_tokens)
    return round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0


def evaluate_task(prompt_id: str, actual: dict | None, expected: dict) -> dict:
    """Compare task-relevant fields; keep descriptive differences visible."""
    if not isinstance(actual, dict):
        return {"task_correct": False, "evaluation_error": "No valid output"}

    if prompt_id == "change_information_extractor":
        a = actual.get("extracted_change", {})
        e = expected.get("extracted_change", {})
        stable_fields = [
            "change_type", "affected_system", "environment",
            "requires_downtime", "rollback_plan_available",
            "testing_completed", "missing_information",
        ]
        stable_matches = {
            field: norm(a.get(field)) == norm(e.get(field))
            for field in stable_fields
        }
        title_f1 = token_f1(e.get("change_title"), a.get("change_title"))
        impact_f1 = token_f1(e.get("business_impact"), a.get("business_impact"))
        text_f1 = round((title_f1 + impact_f1) / 2, 4)
        correct = all(stable_matches.values()) and title_f1 >= 0.5 and impact_f1 >= 0.5
        return {
            "task_correct": correct,
            "stable_field_accuracy": safe_rate(
                sum(stable_matches.values()), len(stable_matches)
            ),
            "change_title_token_f1": title_f1,
            "business_impact_token_f1": impact_f1,
            "descriptive_text_token_f1": text_f1,
            "extraction_confidence_absolute_error": round(
                abs(float(actual.get("extraction_confidence", 0))
                    - float(expected.get("extraction_confidence", 0))), 4
            ),
        }

    if prompt_id == "change_risk_classifier":
        a = actual.get("assessment", {})
        e = expected.get("assessment", {})
        score_error = abs(float(a.get("risk_score", 0)) - float(e.get("risk_score", 0)))
        return {
            "task_correct": norm(a.get("risk_level")) == norm(e.get("risk_level")),
            "risk_level_correct": norm(a.get("risk_level")) == norm(e.get("risk_level")),
            "risk_score_absolute_error": round(score_error, 3),
            "advisory_board_decision_correct": (
                actual.get("requires_change_advisory_board")
                == expected.get("requires_change_advisory_board")
            ),
        }

    if prompt_id == "change_policy_validator":
        actual_controls = {
            c.get("control_name"): c.get("status")
            for c in actual.get("controls", [])
        }
        expected_controls = {
            c.get("control_name"): c.get("status")
            for c in expected.get("controls", [])
        }
        names = list(expected_controls)
        matches = {
            name: actual_controls.get(name) == expected_controls[name]
            for name in names
        }
        compliance_correct = (
            actual.get("policy_compliant") == expected.get("policy_compliant")
        )
        # Flag explanations that explicitly admit missing evidence while marking Pass.
        unsupported_passes = sum(
            1 for c in actual.get("controls", [])
            if c.get("status") == "Pass"
            and any(term in norm(c.get("explanation"))
                    for term in ("not provided", "not available", "insufficient evidence"))
        )
        correct = (
            len(actual_controls) == 10
            and all(matches.values())
            and compliance_correct
        )
        return {
            "task_correct": correct,
            "control_status_accuracy": safe_rate(
                sum(matches.values()), len(matches)
            ),
            "policy_compliance_correct": compliance_correct,
            "control_count": len(actual_controls),
            "unsupported_pass_explanation_count": unsupported_passes,
        }

    if prompt_id == "approval_recommendation_generator":
        fields = [
            "approval_status", "approval_required", "risk_level",
            "policy_compliant", "required_actions", "approver_role",
            "rollback_required",
        ]
        matches = {
            field: (
                norm(actual.get(field)) == norm(expected.get(field))
            )
            for field in fields
        }
        return {
            "task_correct": all(matches.values()),
            "approval_status_correct": matches["approval_status"],
            "approval_field_accuracy": safe_rate(
                sum(matches.values()), len(matches)
            ),
            "policy_consistency": not (
                actual.get("approval_status") == "Approve"
                and actual.get("policy_compliant") is False
            ),
        }

    return {"task_correct": False, "evaluation_error": "Unknown prompt ID"}


def macro_f1(records: list[dict[str, Any]]) -> float | None:
    pairs = [
        (r.get("expected_label"), r.get("actual_label"))
        for r in records
        if r.get("expected_label") is not None
        and r.get("actual_label") is not None
    ]
    if not pairs:
        return None
    labels = sorted({label for pair in pairs for label in pair})
    scores = []
    for label in labels:
        tp = sum(e == label and a == label for e, a in pairs)
        fp = sum(e != label and a == label for e, a in pairs)
        fn = sum(e == label and a != label for e, a in pairs)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        scores.append(
            2 * precision * recall / (precision + recall)
            if precision + recall else 0.0
        )
    return round(statistics.mean(scores), 4)


def calculate_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(records)
    first_pass = sum(bool(r.get("schema_valid_first_pass")) for r in records)
    after_repair = sum(bool(r.get("schema_valid_after_repair")) for r in records)
    correct = sum(bool(r.get("task_correct")) for r in records)
    repairs = sum(bool(r.get("repair_attempted")) for r in records)

    latencies = [float(r["latency_ms"]) for r in records if r.get("latency_ms") is not None]
    input_tokens = [int(r["input_tokens"]) for r in records if r.get("input_tokens") is not None]
    output_tokens = [int(r["output_tokens"]) for r in records if r.get("output_tokens") is not None]

    result = {
        "total_cases": total,
        "task_accuracy": safe_rate(correct, total),
        "schema_validity_first_pass": safe_rate(first_pass, total),
        "schema_validity_after_repair": safe_rate(after_repair, total),
        "repair_attempt_rate": safe_rate(repairs, total),
        "latency_p50_ms": percentile(latencies, 0.50),
        "latency_p95_ms": percentile(latencies, 0.95),
        "latency_mean_ms": round(statistics.mean(latencies), 3) if latencies else None,
        "input_tokens_total": sum(input_tokens),
        "output_tokens_total": sum(output_tokens),
        "input_tokens_mean": round(statistics.mean(input_tokens), 2) if input_tokens else None,
        "output_tokens_mean": round(statistics.mean(output_tokens), 2) if output_tokens else None,
    }

    if any(r.get("expected_label") is not None for r in records):
        result["macro_f1"] = macro_f1(records)

    # Aggregate numeric task-specific metrics without hiding their definitions.
    task_metric_names = sorted({
        key
        for record in records
        for key, value in (record.get("task_metrics") or {}).items()
        if isinstance(value, (int, float)) and not isinstance(value, bool)
    })
    for name in task_metric_names:
        values = [
            record["task_metrics"][name]
            for record in records
            if isinstance((record.get("task_metrics") or {}).get(name), (int, float))
            and not isinstance((record.get("task_metrics") or {}).get(name), bool)
        ]
        if values:
            result[f"mean_{name}"] = round(statistics.mean(values), 4)

    return result


def group_metrics(records: list[dict[str, Any]], group_by: str = "model") -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        groups.setdefault(str(record.get(group_by, "unknown")), []).append(record)
    return [
        {group_by: key, **calculate_metrics(group)}
        for key, group in sorted(groups.items())
    ]
