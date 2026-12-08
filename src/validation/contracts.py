
from typing import Any, Literal, NotRequired, TypedDict


ValidationStatus = Literal[
    "passed",
    "failed",
    "not_applicable",
    "inconclusive",
    "error"
]


RecommendationValidationStatus = Literal[
    "validated",
    "rejected",
    "inconclusive",
    "not_executable"
]


class ValidationCheck(TypedDict):
    status: ValidationStatus
    summary: str
    details: dict[str, Any]


class ValidationResult(TypedDict):
    recommendation_id: NotRequired[int]

    sql_validation: ValidationCheck
    semantic_validation: ValidationCheck
    plan_validation: ValidationCheck
    performance_validation: ValidationCheck

    overall_status: RecommendationValidationStatus

    regression_detected: NotRequired[bool | None]

    validation_summary: str
    validation_details: dict[str, Any]
