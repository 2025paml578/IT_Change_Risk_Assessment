import unittest
from pydantic import ValidationError

from schemas.change_schemas import PolicyValidationOutput


REQUIRED_CONTROLS = [
    "Change identification",
    "Affected system",
    "Environment",
    "Business impact",
    "Testing",
    "Rollback",
    "Downtime",
    "Risk review",
    "Implementation readiness",
    "Recovery readiness",
]


def make_controls(status="Pass"):
    return [
        {
            "control_name": name,
            "status": status,
            "explanation": "Evidence was evaluated for this control.",
        }
        for name in REQUIRED_CONTROLS
    ]


class TestPolicyValidation(unittest.TestCase):

    def test_valid_compliant_policy(self):
        result = PolicyValidationOutput(
            controls=make_controls(),
            policy_compliant=True,
            violations=[],
            mandatory_actions=[],
        )
        self.assertTrue(result.policy_compliant)

    def test_all_pass_but_non_compliant_is_rejected(self):
        with self.assertRaises(ValidationError):
            PolicyValidationOutput(
                controls=make_controls(),
                policy_compliant=False,
                violations=["Unspecified violation"],
                mandatory_actions=["Investigate"],
            )

    def test_unresolved_control_but_compliant_is_rejected(self):
        controls = make_controls()
        controls[0]["status"] = "Not_Provided"

        with self.assertRaises(ValidationError):
            PolicyValidationOutput(
                controls=controls,
                policy_compliant=True,
                violations=[],
                mandatory_actions=[],
            )

    def test_additional_control_is_rejected(self):
        controls = make_controls()
        controls.append({
            "control_name": "Dependencies",
            "status": "Fail",
            "explanation": "Additional control.",
        })

        with self.assertRaises(ValidationError):
            PolicyValidationOutput(
                controls=controls,
                policy_compliant=False,
                violations=["Dependencies"],
                mandatory_actions=["Resolve dependencies"],
            )

    def test_missing_control_is_rejected(self):
        with self.assertRaises(ValidationError):
            PolicyValidationOutput(
                controls=make_controls()[:-1],
                policy_compliant=True,
                violations=[],
                mandatory_actions=[],
            )

    def test_duplicate_control_is_rejected(self):
        controls = make_controls()
        controls[-1]["control_name"] = controls[0]["control_name"]

        with self.assertRaises(ValidationError):
            PolicyValidationOutput(
                controls=controls,
                policy_compliant=True,
                violations=[],
                mandatory_actions=[],
            )

    def test_non_compliant_policy_requires_violations(self):
        controls = make_controls()
        controls[0]["status"] = "Fail"

        with self.assertRaises(ValidationError):
            PolicyValidationOutput(
                controls=controls,
                policy_compliant=False,
                violations=[],
                mandatory_actions=["Resolve failed control"],
            )

    def test_non_compliant_policy_requires_actions(self):
        controls = make_controls()
        controls[0]["status"] = "Not_Provided"

        with self.assertRaises(ValidationError):
            PolicyValidationOutput(
                controls=controls,
                policy_compliant=False,
                violations=["Change identification is not provided"],
                mandatory_actions=[],
            )


if __name__ == "__main__":
    unittest.main()
