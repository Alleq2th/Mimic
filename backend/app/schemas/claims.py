"""
Strongly typed claim provenance models (Task 03.2.1).

Claim category, source type and verification status are real enum-typed fields:
arbitrary strings are rejected at validation time. Values serialize as plain
strings, so stored JSON keeps the same shape as Task 03.2 plans.
"""
from enum import Enum
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ClaimCategory(str, Enum):
    PRODUCT_FEATURE = "product_feature"
    PRODUCT_INTEGRATION = "product_integration"
    PERFORMANCE_METRIC = "performance_metric"
    FINANCIAL_OUTCOME = "financial_outcome"
    SECURITY_COMPLIANCE = "security_compliance"
    CUSTOMER_EVIDENCE = "customer_evidence"
    MEDICAL_LEGAL = "medical_legal"
    CREATIVE_METAPHOR = "creative_metaphor"
    HYPOTHETICAL_EXAMPLE = "hypothetical_example"
    CONCEPTUAL_EXPLANATION = "conceptual_explanation"   # legacy (Task 03.2); still accepted
    GENERAL_STATEMENT = "general_statement"
    CALL_TO_ACTION = "call_to_action"
    # Task 03.2.2
    COMPETITIVE_COMPARISON = "competitive_comparison"    # superiority / market-leading / "better than"
    INDUSTRY_STATISTIC = "industry_statistic"            # numbers, shares, rates about the world
    GENERAL_FACTUAL_ASSERTION = "general_factual_assertion"  # established-fact framing, absolutes, audience-wide claims
    TECHNICAL_EXPLANATION = "technical_explanation"      # explanation of how a subject area works
    PERSUASIVE_OPINION = "persuasive_opinion"            # subjective positioning, no checkable fact


class ClaimSourceType(str, Enum):
    USER_BRIEF_EXPLICIT = "user_brief_explicit"
    USER_BRIEF_INFERRED = "user_brief_inferred"
    VERIFIED_EVIDENCE = "verified_evidence"
    CREATIVE_INTERPRETATION = "creative_interpretation"
    HYPOTHETICAL_EXAMPLE = "hypothetical_example"
    UNVERIFIED_ASSUMPTION = "unverified_assumption"


class ClaimVerificationStatus(str, Enum):
    VERIFIED = "verified"
    USER_SUPPLIED = "user_supplied"
    CREATIVE_LICENSE = "creative_license"
    UNVERIFIED = "unverified"
    FLAGGED_UNSUPPORTED = "flagged_unsupported"


# Categories that assert something checkable about the world or the product.
MATERIAL_CATEGORIES = {
    ClaimCategory.PRODUCT_FEATURE,
    ClaimCategory.PRODUCT_INTEGRATION,
    ClaimCategory.PERFORMANCE_METRIC,
    ClaimCategory.FINANCIAL_OUTCOME,
    ClaimCategory.SECURITY_COMPLIANCE,
    ClaimCategory.CUSTOMER_EVIDENCE,
    ClaimCategory.MEDICAL_LEGAL,
    ClaimCategory.COMPETITIVE_COMPARISON,
    ClaimCategory.INDUSTRY_STATISTIC,
    ClaimCategory.GENERAL_FACTUAL_ASSERTION,
}

# Explanatory categories: not blocking on their own, but never "verified" without
# evidence; they carry an unverified status and a warning note.
EXPLANATORY_CATEGORIES = {
    ClaimCategory.TECHNICAL_EXPLANATION,
    ClaimCategory.CONCEPTUAL_EXPLANATION,
    ClaimCategory.GENERAL_STATEMENT,
}


class ClaimMetadata(BaseModel):
    """Structured provenance for one assertion made by a plan (narration, on-screen text or script)."""

    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)

    claim_text: str = Field(..., description="Verbatim text of the claim")
    claim_category: ClaimCategory = Field(default=ClaimCategory.GENERAL_STATEMENT)
    source_type: ClaimSourceType = Field(default=ClaimSourceType.UNVERIFIED_ASSUMPTION)
    supporting_reference: Optional[str] = Field(
        default=None, description="Brief field the claim is traced to, e.g. 'brief.explicit_features[0]'"
    )
    supporting_evidence: Optional[str] = Field(
        default=None, description="Exact user-supplied text that supports the claim"
    )
    verification_status: ClaimVerificationStatus = Field(default=ClaimVerificationStatus.UNVERIFIED)
    location: Optional[str] = Field(
        default=None, description="Where the claim appears: narration, typography:<role>, title, script.hook, ..."
    )
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    warning_notes: Optional[str] = Field(default=None)

    @property
    def is_material(self) -> bool:
        return ClaimCategory(self.claim_category) in MATERIAL_CATEGORIES


def coerce_legacy_claims(value: Any) -> Any:
    """
    Backward compatibility for stored plans:
    - None -> []
    - bare strings (pre-typed storage) -> unverified general statements
    - dicts are passed through and validated normally
    """
    if value is None:
        return []
    if not isinstance(value, list):
        return value
    out: List[Any] = []
    for item in value:
        if isinstance(item, str):
            out.append({
                "claim_text": item,
                "claim_category": ClaimCategory.GENERAL_STATEMENT.value,
                "source_type": ClaimSourceType.UNVERIFIED_ASSUMPTION.value,
                "verification_status": ClaimVerificationStatus.UNVERIFIED.value,
                "warning_notes": "Legacy untyped claim loaded without provenance.",
            })
        else:
            out.append(item)
    return out
