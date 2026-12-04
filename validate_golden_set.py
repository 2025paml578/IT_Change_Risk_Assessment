import json
from pathlib import Path

from schemas.change_schemas import (
    ChangeExtractionInput,
    ChangeExtractionOutput,
    RiskClassificationOutput,
    PolicyValidationOutput,
    ApprovalRecommendationOutput,
)

DATA_FILE = Path("data/golden_set.jsonl")

EXPECTED_SCHEMAS = {
    "change_information_extractor": ChangeExtractionOutput,
    "change_risk_classifier": RiskClassificationOutput,
    "change_policy_validator": PolicyValidationOutput,
    "approval_recommendation_generator": ApprovalRecommendationOutput,
}


def main():
    total = 0
    errors = []

    with DATA_FILE.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            total += 1
            case = {}

            try:
                case = json.loads(line)

                if "case_id" not in case:
                    raise ValueError("Missing case_id")

                ChangeExtractionInput.model_validate(case["input"])

                expected = case["expected"]

                for prompt_id, schema in EXPECTED_SCHEMAS.items():
                    if prompt_id not in expected:
                        raise ValueError(
                            f"Missing expected output for {prompt_id}"
                        )

                    schema.model_validate(expected[prompt_id])

            except Exception as exc:
                case_id = case.get("case_id", f"line-{line_number}")
                errors.append((case_id, str(exc)))

    print("\nGOLDEN DATASET VALIDATION")
    print("=" * 55)
    print("Total cases:", total)
    print("Valid cases:", total - len(errors))
    print("Invalid cases:", len(errors))

    for case_id, error in errors:
        print(f"\n{case_id}:")
        print(error)

    if not errors and total == 20:
        print("\nPASS: All 20 cases passed Pydantic validation.")
    else:
        print("\nVALIDATION FAILED")


if __name__ == "__main__":
    main()
