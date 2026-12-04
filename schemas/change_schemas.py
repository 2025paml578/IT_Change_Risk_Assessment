
from enum import Enum
from typing import List, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


# ============================================================
# 1. COMMON ENUMS
# ============================================================

class Environment(str, Enum):
    DEVELOPMENT = "Development"
    TEST = "Test"
    STAGING = "Staging"
    PRODUCTION = "Production"


class ChangeType(str, Enum):
    SOFTWARE = "Software"
    DATABASE = "Database"
    NETWORK = "Network"
    INFRASTRUCTURE = "Infrastructure"
    SECURITY = "Security"
    APPLICATION = "Application"
    OTHER = "Other"


class RiskLevel(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class ApprovalStatus(str, Enum):
    APPROVE = "Approve"
    REJECT = "Reject"
    NEEDS_INFORMATION = "Needs_Information"


class ControlStatus(str, Enum):
    PASS = "Pass"
    FAIL = "Fail"
    NOT_PROVIDED = "Not_Provided"


# ============================================================
# 2. COMMON BASE MODEL
# ============================================================

class StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )


# ============================================================
# 3. PROMPT 1: CHANGE INFORMATION EXTRACTOR
# ============================================================

class ChangeExtractionInput(StrictModel):
    change_description: str = Field(
        min_length=10,
        max_length=5000
    )
    requester: str = Field(
        min_length=2,
        max_length=100
    )
    environment: Environment
    planned_date: Optional[str] = None


class ChangeDetails(StrictModel):
    change_title: str = Field(
        min_length=5,
        max_length=150
    )
    change_type: ChangeType
    affected_system: str = Field(
        min_length=2,
        max_length=150
    )
    environment: Environment
    business_impact: str = Field(
        min_length=10,
        max_length=1000
    )
    requires_downtime: bool
    rollback_plan_available: bool
    testing_completed: bool
    missing_information: List[str] = Field(
        default_factory=list
    )


class ChangeExtractionOutput(StrictModel):
    extracted_change: ChangeDetails
    extraction_confidence: float = Field(
        ge=0,
        le=1
    )
    extraction_notes: str = Field(
        min_length=5,
        max_length=500
    )


# ============================================================
# 4. PROMPT 2: CHANGE RISK CLASSIFIER
# ============================================================

class RiskClassificationInput(StrictModel):
    change: ChangeDetails
    requester: str = Field(
        min_length=2,
        max_length=100
    )


class RiskAssessment(StrictModel):
    risk_level: RiskLevel
    risk_score: int = Field(
        ge=1,
        le=100
    )
    risk_factors: List[str] = Field(
        min_length=1,
        max_length=10
    )
    rationale: str = Field(
        min_length=20,
        max_length=1000
    )

    @model_validator(mode="after")
    def validate_risk_score_category(self):
        ranges = {
            RiskLevel.LOW: (1, 25),
            RiskLevel.MEDIUM: (26, 50),
            RiskLevel.HIGH: (51, 75),
            RiskLevel.CRITICAL: (76, 100),
        }
        lower, upper = ranges[self.risk_level]
        if not lower <= self.risk_score <= upper:
            raise ValueError(
                "Risk score and category must agree. "
                f"{self.risk_level.value} requires a score "
                f"between {lower} and {upper}."
            )
        return self


class RiskClassificationOutput(StrictModel):
    assessment: RiskAssessment
    requires_change_advisory_board: bool
    confidence: float = Field(
        ge=0,
        le=1
    )


# ============================================================
# 5. PROMPT 3: CHANGE POLICY VALIDATOR
# ============================================================

class PolicyValidationInput(StrictModel):
    change: ChangeDetails
    risk: RiskAssessment


class PolicyControl(StrictModel):
    control_name: str = Field(
        min_length=3,
        max_length=100
    )
    status: ControlStatus
    explanation: str = Field(
        min_length=5,
        max_length=500
    )


class PolicyValidationOutput(StrictModel):
    controls: List[PolicyControl] = Field(
        min_length=1,
        max_length=15
    )
    policy_compliant: bool
    violations: List[str] = Field(
        default_factory=list
    )
    mandatory_actions: List[str] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def check_policy_consistency(self):
        required_controls = {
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
        }

        actual_names = [control.control_name for control in self.controls]

        if len(actual_names) != 10 or set(actual_names) != required_controls:
            raise ValueError(
                "Exactly the ten defined policy controls must be supplied, "
                "with no missing or additional controls."
            )

        if len(actual_names) != len(set(actual_names)):
            raise ValueError("Policy control names must be unique.")

        unresolved = [
            control for control in self.controls
            if control.status != ControlStatus.PASS
        ]

        if not unresolved:
            if not self.policy_compliant:
                raise ValueError(
                    "All ten controls pass, so policy_compliant must be true."
                )
            if self.violations:
                raise ValueError(
                    "A compliant result cannot contain policy violations."
                )
            if self.mandatory_actions:
                raise ValueError(
                    "A compliant result cannot contain mandatory actions."
                )
        else:
            if self.policy_compliant:
                raise ValueError(
                    "A result with unresolved controls cannot be compliant."
                )
            if not self.violations:
                raise ValueError(
                    "Non-compliant results must identify policy violations."
                )
            if not self.mandatory_actions:
                raise ValueError(
                    "Non-compliant results must specify mandatory actions."
                )

        return self



# ============================================================
# 6. PROMPT 4: APPROVAL RECOMMENDATION GENERATOR
# ============================================================

class ApprovalRecommendationInput(StrictModel):
    change: ChangeDetails
    risk: RiskAssessment
    policy: PolicyValidationOutput


class ApprovalRecommendationOutput(StrictModel):
    approval_status: ApprovalStatus
    approval_required: bool
    risk_level: RiskLevel
    policy_compliant: bool

    recommendation: str = Field(
        min_length=20,
        max_length=1500
    )

    required_actions: List[str] = Field(
        default_factory=list
    )

    approver_role: str = Field(
        min_length=3,
        max_length=100
    )

    rollback_required: bool

    justification: str = Field(
        min_length=20,
        max_length=1000
    )

    @model_validator(mode="after")
    def enforce_business_rules(self):

        # Business Rule 1:
        # High/Critical risk changes with policy violations
        # cannot be approved.

        if (
            self.risk_level in [
                RiskLevel.HIGH,
                RiskLevel.CRITICAL
            ]
            and not self.policy_compliant
            and self.approval_status == ApprovalStatus.APPROVE
        ):
            raise ValueError(
                "High or Critical risk changes with "
                "policy violations cannot be approved."
            )

        # Business Rule 2:
        # A policy-non-compliant change cannot be recommended
        # for approval.

        if (
            not self.policy_compliant
            and self.approval_status == ApprovalStatus.APPROVE
        ):
            raise ValueError(
                "A policy-non-compliant change cannot receive "
                "an Approve recommendation."
            )

        # Business Rule 3:
        # Requests for additional information must specify
        # what information or action is required.

        if (
            self.approval_status == ApprovalStatus.NEEDS_INFORMATION
            and not self.required_actions
        ):
            raise ValueError(
                "Additional information requests must "
                "specify the required actions."
            )

        # Business Rule 4:
        # Rejected changes must have a justification.

        if (
            self.approval_status == ApprovalStatus.REJECT
            and not self.justification
        ):
            raise ValueError(
                "Rejected changes must include a justification."
            )

        return self


# ============================================================
# 7. SCHEMA REGISTRY
# ============================================================

PROMPT_SCHEMAS = {
    "change_information_extractor": {
        "input": ChangeExtractionInput,
        "output": ChangeExtractionOutput,
    },
    "change_risk_classifier": {
        "input": RiskClassificationInput,
        "output": RiskClassificationOutput,
    },
    "change_policy_validator": {
        "input": PolicyValidationInput,
        "output": PolicyValidationOutput,
    },
    "approval_recommendation_generator": {
        "input": ApprovalRecommendationInput,
        "output": ApprovalRecommendationOutput,
    },
}
