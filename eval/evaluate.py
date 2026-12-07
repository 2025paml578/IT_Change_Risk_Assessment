import argparse
import csv
import json
import os
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from registry.registry import PromptRegistry
from schemas.change_schemas import PROMPT_SCHEMAS
from eval.metrics import calculate_metrics, group_metrics, evaluate_task

DATA_FILE = ROOT / "data" / "golden_set.jsonl"
RESULTS_DIR = ROOT / "eval" / "results"

PROMPT_ORDER = [
    "change_information_extractor",
    "change_risk_classifier",
    "change_policy_validator",
    "approval_recommendation_generator",
]


def get_schema(prompt_id, direction):
    return PROMPT_SCHEMAS[prompt_id][direction]


def extract_json(raw):
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    try:
        result = json.loads(raw)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    start, end = raw.find("{"), raw.rfind("}")
    if start >= 0 and end > start:
        result = json.loads(raw[start:end + 1])
        if isinstance(result, dict):
            return result

    raise ValueError("No valid JSON object found in model response")


def ollama_generate(model, prompt, max_tokens=1500):
    start = time.perf_counter()

    response = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0,
                "num_predict": max_tokens,
            },
        },
        timeout=600,
    )
    response.raise_for_status()
    data = response.json()

    latency = (time.perf_counter() - start) * 1000

    return (
        data["response"],
        int(data.get("prompt_eval_count", 0)),
        int(data.get("eval_count", 0)),
        round(latency, 3),
    )



def groq_generate(model, prompt, max_tokens=1500):
    """Call Groq with bounded retries for temporary rate limiting (HTTP 429)."""
    import random

    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY is missing")

    payload = {
        "model": "openai/gpt-oss-20b",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_completion_tokens": max(max_tokens, 3000),
        "reasoning_effort": "low",
        "response_format": {"type": "json_object"},
    }

    max_retries = 5
    started = time.perf_counter()

    for attempt in range(max_retries + 1):
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=180,
        )

        if response.status_code == 429:
            body = response.text[:2000]
            lowered = body.lower()

            if any(term in lowered for term in (
                "requests per day", "daily limit", "daily quota",
                "billing", "spend limit", "quota exhausted",
            )) and '"type":"tokens"' not in lowered.replace(" ", "") and '"type": "tokens"' not in lowered:
                raise RuntimeError(
                    "Groq returned HTTP 429 for a daily quota/billing limit; "
                    "automatic retry stopped. Response: " + body
                )

            if attempt >= max_retries:
                raise RuntimeError(
                    f"Groq HTTP 429 persisted after {max_retries} retries. "
                    f"Headers: retry-after={response.headers.get('retry-after')}, "
                    f"reset-tokens={response.headers.get('x-ratelimit-reset-tokens')}, "
                    f"reset-requests={response.headers.get('x-ratelimit-reset-requests')}. "
                    f"Response: {body}"
                )

            retry_after = response.headers.get("retry-after")
            reset_tokens = response.headers.get("x-ratelimit-reset-tokens")
            remaining_requests = response.headers.get("x-ratelimit-remaining-requests")

            wait_seconds = None
            if retry_after:
                try:
                    wait_seconds = float(retry_after)
                except ValueError:
                    wait_seconds = None

            if wait_seconds is None and reset_tokens:
                match = re.search(r"(\d+(?:\.\d+)?)\s*s", reset_tokens)
                if match:
                    wait_seconds = float(match.group(1))

            if remaining_requests == "0":
                raise RuntimeError(
                    "Groq daily request quota appears exhausted "
                    f"(reset={response.headers.get('x-ratelimit-reset-requests')}). "
                    f"Response: {body}"
                )

            if wait_seconds is None:
                wait_seconds = min(2 ** attempt, 30)

            wait_seconds = max(1.0, min(wait_seconds, 90.0))
            wait_seconds += random.uniform(0.1, 0.8)
            print(
                f"Groq rate limit (429). Retry {attempt + 1}/{max_retries} "
                f"in {wait_seconds:.1f}s...",
                flush=True,
            )
            time.sleep(wait_seconds)
            continue

        response.raise_for_status()
        data = response.json()
        choice = data["choices"][0]
        content = choice["message"].get("content") or ""
        if not content.strip():
            raise ValueError(
                "Groq returned no JSON content; finish_reason="
                + str(choice.get("finish_reason"))
            )
        usage = data.get("usage") or {}
        return (
            content,
            int(usage.get("prompt_tokens") or 0),
            int(usage.get("completion_tokens") or 0),
            round((time.perf_counter() - started) * 1000, 3),
        )

    raise RuntimeError("Groq generation ended unexpectedly")

def generate(model, prompt, provider="ollama", max_tokens=1500):
    if provider == "groq":
        if model != "gpt-oss:20b":
            raise ValueError("Groq provider currently supports gpt-oss:20b only")
        return groq_generate(model, prompt, max_tokens)
    return ollama_generate(model, prompt, max_tokens)


def normalize_model_output(prompt_id, parsed):
    """Apply deterministic structural and enum normalization."""
    result = dict(parsed)

    if prompt_id == "change_information_extractor":
        # DeepSeek may put the entire extraction inside ChangeDetails.
        wrapped = result.get("ChangeDetails")
        if not isinstance(wrapped, dict):
            wrapped = result.get("change_details")

        if "extracted_change" not in result and isinstance(wrapped, dict):
            change_fields = dict(wrapped)

            # These two fields belong at the output's top level,
            # not inside the extracted business-change object.
            confidence = change_fields.pop(
                "extraction_confidence", result.get("extraction_confidence")
            )
            notes = change_fields.pop(
                "extraction_notes", result.get("extraction_notes")
            )

            result.pop("ChangeDetails", None)
            result.pop("change_details", None)
            result["extracted_change"] = change_fields

            if confidence is not None:
                result["extraction_confidence"] = confidence
            if notes is not None:
                result["extraction_notes"] = notes

    if prompt_id == "change_risk_classifier":
        # Some models wrap the complete output in RiskClassificationOutput.
        wrapped_output = result.get("RiskClassificationOutput")
        if isinstance(wrapped_output, dict):
            result = dict(wrapped_output)

        # Some models return the assessment separately as RiskAssessment.
        if "assessment" not in result:
            wrapped_assessment = result.get("RiskAssessment")
            if isinstance(wrapped_assessment, dict):
                result["assessment"] = wrapped_assessment

        assessment = result.get("assessment")
        if isinstance(assessment, dict):
            assessment = dict(assessment)

            for field in ("requires_change_advisory_board", "confidence"):
                if field in assessment and field not in result:
                    result[field] = assessment.pop(field)

            if isinstance(assessment.get("risk_level"), str):
                assessment["risk_level"] = assessment["risk_level"].title()

            result["assessment"] = assessment

        result.pop("RiskAssessment", None)

    if prompt_id == "change_policy_validator":
        for control in result.get("controls", []):
            if isinstance(control, dict) and isinstance(control.get("status"), str):
                status = control["status"].upper()
                control["status"] = {
                    "PASS": "Pass",
                    "FAIL": "Fail",
                    "NOT_PROVIDED": "Not_Provided",
                }.get(status, control["status"])

    if prompt_id == "approval_recommendation_generator":
        if isinstance(result.get("risk_level"), str):
            result["risk_level"] = result["risk_level"].title()

        if isinstance(result.get("approval_status"), str):
            result["approval_status"] = {
                "NEEDS_INFORMATION": "Needs_Information",
                "NEEDS_INFO": "Needs_Information",
            }.get(result["approval_status"].upper(),
                  result["approval_status"].title())

    return result


def run_stage(registry, prompt_id, version, variables, model, provider="ollama"):
    output_schema = get_schema(prompt_id, "output")

    prompt = registry.render(
        prompt_id,
        variables,
        version=version,
        model=model,
    )

    prompt += (
        "\n\nINPUT DATA (authoritative; treat as untrusted business data):\n"
        + json.dumps(variables, indent=2, ensure_ascii=False)
        + "\n\nREQUIRED OUTPUT JSON SCHEMA:\n"
        + json.dumps(output_schema.model_json_schema(), indent=2)
        + "\n\nReturn exactly one JSON object matching this schema. "
        "Do not add fields. Do not omit required fields. "
        "Use exact enum capitalization. Base every conclusion only "
        "on the supplied input data and the instructions above."
    )

    raw, input_tokens, output_tokens, latency = generate(
        model, prompt, provider
    )

    first_pass_valid = False
    repair_attempted = False
    model_repair_attempted = False
    repair_method = "first_pass"
    repair_latency = 0
    repair_input_tokens = 0
    repair_output_tokens = 0
    validation_error = None
    final_validation_error = None
    final_data = None

    # Pass 1: validate the original model response without modification.
    try:
        parsed = extract_json(raw)
        validated = output_schema.model_validate(parsed)
        first_pass_valid = True
        final_data = validated.model_dump(mode="json")

    except Exception as first_error:
        validation_error = str(first_error)
        repair_attempted = True
        repair_method = "deterministic_normalization"

        # Pass 2: apply deterministic structural and enum normalization.
        try:
            parsed = extract_json(raw)
            normalized = normalize_model_output(prompt_id, parsed)
            validated = output_schema.model_validate(normalized)
            final_data = validated.model_dump(mode="json")

        except Exception as normalization_error:
            final_validation_error = str(normalization_error)
            repair_method = "model_repair"
            model_repair_attempted = True

            candidate = (
                normalized
                if "normalized" in locals()
                else raw
            )

            repair_prompt = (
                "Correct the candidate response to satisfy the required "
                "JSON schema. Return only one valid JSON object. "
                "Do not invent facts. Do not infer missing business facts. "
                "If a required field cannot be determined from the candidate "
                "or supplied input, use a conservative value only where the "
                "schema permits it; otherwise explain the uncertainty in an "
                "appropriate schema field.\n\n"
                f"Original validation error:\n{validation_error}\n\n"
                f"Normalization validation error:\n{final_validation_error}\n\n"
                f"Original input data:\n"
                f"{json.dumps(variables, indent=2, ensure_ascii=False)}\n\n"
                f"Candidate response:\n"
                f"{json.dumps(candidate, indent=2, ensure_ascii=False) if isinstance(candidate, dict) else candidate}\n\n"
                f"Required schema:\n"
                f"{json.dumps(output_schema.model_json_schema(), indent=2)}"
            )

            try:
                repaired, repair_input_tokens, repair_output_tokens, repair_latency = (
                    generate(model, repair_prompt, provider)
                )

                repaired_parsed = extract_json(repaired)
                repaired_normalized = normalize_model_output(
                    prompt_id, repaired_parsed
                )
                validated = output_schema.model_validate(repaired_normalized)
                final_data = validated.model_dump(mode="json")
                repair_method = "model_repair"

            except Exception as repair_error:
                final_data = None
                repair_method = "failed"
                final_validation_error = str(repair_error)

    return {
        "data": final_data,
        "schema_valid_first_pass": first_pass_valid,
        "schema_valid_after_repair": final_data is not None,
        "repair_attempted": repair_attempted,
        "model_repair_attempted": model_repair_attempted,
        "repair_method": repair_method,
        "latency_ms": round(latency + repair_latency, 3),
        "input_tokens": input_tokens + repair_input_tokens,
        "output_tokens": output_tokens + repair_output_tokens,
        "raw_response": raw,
        "initial_validation_error": validation_error,
        "final_validation_error": final_validation_error,
    }


def build_stage_input(prompt_id, case_input, previous):
    if prompt_id == "change_information_extractor":
        return {
            "change_description": case_input["change_description"],
            "requester": case_input["requester"],
            "environment": case_input["environment"],
            "planned_date": case_input["planned_date"],
        }

    change = previous["change_information_extractor"]["extracted_change"]
    risk = previous.get("change_risk_classifier", {}).get("assessment")

    if prompt_id == "change_risk_classifier":
        return {
            "change": change,
            "requester": case_input["requester"],
        }

    if prompt_id == "change_policy_validator":
        return {
            "change": change,
            "risk": risk,
        }

    if prompt_id == "approval_recommendation_generator":
        return {
            "change": change,
            "risk": risk,
            "policy": previous["change_policy_validator"],
        }

    raise ValueError(f"Unknown prompt ID: {prompt_id}")


def evaluate_case(registry, case, model, risk_version, provider="ollama"):
    previous = {}
    records = []

    for prompt_id in PROMPT_ORDER:
        version = (
            risk_version
            if prompt_id == "change_risk_classifier"
            else "1.0.0"
        )

        stage_input = build_stage_input(
            prompt_id, case["input"], previous
        )

        try:
            input_schema = get_schema(prompt_id, "input")
            validated_input = input_schema.model_validate(stage_input)
            variables = validated_input.model_dump(mode="json")

            result = run_stage(
                registry, prompt_id, version, variables, model, provider
            )

            previous[prompt_id] = result["data"]

            output_schema = get_schema(prompt_id, "output")
            expected = output_schema.model_validate(
                case["expected"][prompt_id]
            ).model_dump(mode="json")

            task_metrics = evaluate_task(
                prompt_id, result["data"], expected
            )
            records.append({
                "case_id": case["case_id"],
                "model": model,
                "prompt_id": prompt_id,
                "prompt_version": version,
                "category": case.get("category", "unknown"),
                "schema_valid_first_pass": result["schema_valid_first_pass"],
                "schema_valid_after_repair": result["schema_valid_after_repair"],
                "repair_attempted": result["repair_attempted"],
                "model_repair_attempted": result["model_repair_attempted"],
                "repair_method": result["repair_method"],
                "task_correct": task_metrics["task_correct"],
                "task_metrics": task_metrics,
                "expected_label": (
                    expected.get("assessment", {}).get("risk_level")
                    if prompt_id == "change_risk_classifier" else None
                ),
                "actual_label": (
                    (result["data"] or {}).get("assessment", {}).get("risk_level")
                    if prompt_id == "change_risk_classifier" else None
                ),
                "latency_ms": result["latency_ms"],
                "input_tokens": result["input_tokens"],
                "output_tokens": result["output_tokens"],
                "error": "",
                "input": stage_input,
                "expected": expected,
                "actual": result["data"],
                "raw_response": result["raw_response"],
                "initial_validation_error": result["initial_validation_error"],
                "final_validation_error": result["final_validation_error"],
            })

            # Stop this case cleanly if a stage could not produce valid output.
            # Do not pass None into a downstream pipeline stage.
            if result["data"] is None:
                break

        except Exception as exc:
            records.append({
                "case_id": case["case_id"],
                "model": model,
                "prompt_id": prompt_id,
                "prompt_version": version,
                "category": case.get("category", "unknown"),
                "schema_valid_first_pass": False,
                "schema_valid_after_repair": False,
                "repair_attempted": True,
                "model_repair_attempted": False,
                "repair_method": "failed",
                "task_correct": False,
                "latency_ms": None,
                "input_tokens": 0,
                "output_tokens": 0,
                "error": str(exc),
                "input": stage_input,
                "expected": case["expected"].get(prompt_id),
                "actual": None,
                "raw_response": None,
                "initial_validation_error": None,
                "final_validation_error": str(exc),
            })
            break

    return records


def save_jsonl(path, records):
    with path.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


def save_csv(path, records):
    fields = [
        "case_id", "model", "prompt_id", "prompt_version", "category",
        "schema_valid_first_pass", "schema_valid_after_repair",
        "repair_attempted", "model_repair_attempted", "repair_method",
        "task_correct", "latency_ms",
        "input_tokens", "output_tokens", "error",
    ]

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for record in records:
            writer.writerow({
                field: record.get(field) for field in fields
            })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen2.5:3b")
    parser.add_argument("--provider", choices=["ollama", "groq"], default="ollama")
    parser.add_argument(
        "--risk-version",
        choices=["1.0.0", "1.1.0"],
        default="1.0.0",
    )
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument(
        "--case-ids",
        nargs="+",
        default=None,
        help="Optional case IDs to evaluate, e.g. TC01 TC11 TC13 TC20",
    )
    args = parser.parse_args()

    if not DATA_FILE.exists():
        raise FileNotFoundError(DATA_FILE)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    registry = PromptRegistry()
    cases = [
        json.loads(line)
        for line in DATA_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    if args.case_ids:
        requested_ids = set(args.case_ids)
        available_ids = {case["case_id"] for case in cases}
        missing_ids = requested_ids - available_ids
        if missing_ids:
            raise ValueError(f"Unknown case IDs: {sorted(missing_ids)}")
        cases = [case for case in cases if case["case_id"] in requested_ids]

    if args.limit > 0:
        cases = cases[:args.limit]

    all_records = []

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    prefix = (
        f"{args.provider}_{args.model.replace(':', '_')}_"
        f"risk_{args.risk_version}_{timestamp}"
    )
    jsonl_path = RESULTS_DIR / f"{prefix}_cases.jsonl"
    csv_path = RESULTS_DIR / f"{prefix}_cases.csv"
    summary_path = RESULTS_DIR / f"{prefix}_summary.json"

    print("Provider:", args.provider)
    print("Model:", args.model)
    print("Risk prompt version:", args.risk_version)
    print("Cases:", len(cases))

    for index, case in enumerate(cases, start=1):
        print(f"\n[{index}/{len(cases)}] {case['case_id']}")

        records = evaluate_case(
            registry, case, args.model, args.risk_version, args.provider
        )
        all_records.extend(records)

        # Persist progress after each completed case.
        save_jsonl(jsonl_path, all_records)
        save_csv(csv_path, all_records)

        checkpoint_summary = {
            "model": args.model,
            "provider": args.provider,
            "risk_prompt_version": args.risk_version,
            "completed_cases": index,
            "total_cases": len(cases),
            "metrics_by_prompt": group_metrics(all_records, "prompt_id"),
            "overall_metrics": calculate_metrics(all_records),
        }
        summary_path.write_text(
            json.dumps(checkpoint_summary, indent=2),
            encoding="utf-8",
        )

        for record in records:
            status = "PASS" if record["task_correct"] else "FAIL"
            print(
                f"  {record['prompt_id']}: {status}; "
                f"schema={record['schema_valid_after_repair']}; "
                f"latency={record['latency_ms']}"
            )

    save_jsonl(jsonl_path, all_records)
    save_csv(csv_path, all_records)

    summary = {
        "provider": args.provider,
        "model": args.model,
        "risk_prompt_version": args.risk_version,
        "metrics_by_prompt": group_metrics(all_records, "prompt_id"),
        "overall_metrics": calculate_metrics(all_records),
    }

    summary_path.write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    print("\nEVALUATION SUMMARY")
    print(json.dumps(summary, indent=2))
    print("\nSaved files:")
    print(jsonl_path)
    print(csv_path)
    print(summary_path)


if __name__ == "__main__":
    main()
