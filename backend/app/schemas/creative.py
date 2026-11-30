from datetime import datetime, timezone
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field
from .version import CURRENT_SCHEMA_VERSION
from .common import ProductionMode, AspectRatio
from .project import BrandConfig
from .visual_dna import VisualDNAProfile
from .production_plan import AssetReference


from enum import Enum


class ClaimCategory(str, Enum):
    PRODUCT_FEATURE = "product_feature"
    PERFORMANCE_METRIC = "performance_metric"
    FINANCIAL_OUTCOME = "financial_outcome"
    SECURITY_COMPLIANCE = "security_compliance"
    CUSTOMER_EVIDENCE = "customer_evidence"
    CREATIVE_METAPHOR = "creative_metaphor"
    HYPOTHETICAL_EXAMPLE = "hypothetical_example"
    CONCEPTUAL_EXPLANATION = "conceptual_explanation"
    GENERAL_STATEMENT = "general_statement"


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


class ClaimMetadata(BaseModel):
    """Structured claim provenance tracking the source, category, and verification status of assertions."""
    claim_text: str = Field(..., description="Verbatim text of the factual or illustrative claim")
    claim_category: str = Field(default="conceptual_explanation", description="Domain category of the claim")
    source_type: str = Field(default="user_brief_inferred", description="Traceable origin of this claim")
    supporting_reference: Optional[str] = Field(default=None, description="Pointer to brief field, prompt excerpt, or evidence")
    verification_status: str = Field(default="user_supplied", description="Verification or grounding status")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence level in claim validity")
    warning_notes: Optional[str] = Field(default=None, description="Auditor warning if claim is unsupported or risky")


class VisualMetaphorDetail(BaseModel):
    """Detailed visual metaphor specification ensuring concrete, non-abstract visual representations."""
    concept: str = Field(..., description="Core concept or idea being visualized")
    visual_object: str = Field(..., description="Concrete physical or UI object representing the concept")
    rationale: str = Field(..., description="Explainable reason why this object communicates the concept")
    suggested_animation: str = Field(..., description="Specific motion choreography for this metaphor")
    confidence: float = Field(default=0.95, ge=0.0, le=1.0, description="Semantic match confidence")
    renderer_notes: Optional[str] = Field(
        default="Supported via 2D vector canvas; forward-compatible with Remotion / 3D shaders",
        description="Rendering guidelines and execution notes"
    )


class SceneMusicInstructions(BaseModel):
    """Per-scene or plan-level musical and acoustic direction."""
    bgm_mood: str = Field(default="focused_tension", description="Atmospheric musical mood")
    tempo_bpm: Optional[int] = Field(default=120, description="Rhythmic tempo in beats per minute")
    ducking_db: float = Field(default=-14.0, description="Ducking reduction applied under active narration")


class CreativeDirection(BaseModel):
    """A distinct creative vision and execution approach for a video."""
    direction_id: str = Field(..., description="Stable unique identifier for this creative direction")
    title: str = Field(..., description="Descriptive human-readable name of the direction")
    concept: str = Field(..., description="Core creative concept and thematic thesis")
    main_visual_approach: str = Field(..., description="Visual styling, layout structure, and aesthetic language")
    narrative_approach: str = Field(..., description="Storytelling structure, emotional arc, and progression")
    hook_strategy: str = Field(..., description="Hook formulation used to stop scrolling in the first 3 seconds")
    tone: str = Field(..., description="Voice cadence, emotional posture, and energy level")
    color_and_typography_direction: str = Field(..., description="Color harmony and font hierarchy rules")
    motion_language: str = Field(..., description="Movement tendencies, camera motion, and transition style")
    suggested_scene_structure: List[str] = Field(default_factory=list, description="Sequence of planned scene beats")
    why_it_fits: str = Field(..., description="Justification explaining why this direction achieves the brief objective")
    archetype: str = Field(default="minimalist_edutainment", description="Creative archetype category")
    pacing_wpm: int = Field(default=150, description="Target narrator speaking rate in words per minute")
    estimated_scenes: int = Field(default=5, ge=1, le=20, description="Planned number of storyboard scenes")


class CreativeBrief(BaseModel):
    """Structured creative brief defining the user's video requirements."""
    topic: str = Field(..., min_length=2, max_length=500, description="Primary subject or topic of the video")
    prompt: Optional[str] = Field(default=None, description="Freeform prompt or client briefing notes")
    objective: str = Field(
        default="educational",
        description="Campaign objective (e.g., educational, commercial, conversion, product_launch, viral_story)"
    )
    target_audience: str = Field(default="general_tech", description="Target viewer demographic and familiarity")
    platform: str = Field(default="tiktok", description="Target platform (tiktok, instagram_reels, youtube_shorts, linkedin, x)")
    aspect_ratio: AspectRatio = Field(default=AspectRatio.ratio_9_16, description="Video aspect ratio")
    target_duration_seconds: float = Field(
        default=30.0,
        ge=5.0,
        le=300.0,
        description="Requested total video duration in seconds"
    )
    tone: str = Field(default="authoritative_fast_paced", description="Desired tone and voice delivery style")
    call_to_action: Optional[str] = Field(default="Follow for Part 2", description="Desired closing call-to-action")
    brand_identity: Optional[BrandConfig] = Field(default=None, description="Brand palette, typography and logo rules")
    creation_mode: ProductionMode = Field(
        default=ProductionMode.prompt_to_video,
        description="Mode A: prompt_to_video, or Mode B: reference_reconstruction"
    )
    reference_dna_id: Optional[str] = Field(default=None, description="Optional profile ID of Task 02 Visual DNA")
    reference_dna: Optional[VisualDNAProfile] = Field(default=None, description="Direct Visual DNA profile for Mode B")
    asset_references: List[AssetReference] = Field(default_factory=list, description="External or uploaded asset files")
    selected_direction_id: Optional[str] = Field(default=None, description="Pre-selected creative direction ID if already chosen")
    explicit_features: List[str] = Field(default_factory=list, description="Explicit product features supplied by user")
    verified_claims: List[str] = Field(default_factory=list, description="Explicitly verified claims or proof points")
    disallowed_claims: List[str] = Field(default_factory=list, description="Claims or assertions explicitly prohibited by user")


class CreativeDirectionsResponse(BaseModel):
    """Response containing 2-3 genuinely different creative directions."""
    brief_topic: str
    creation_mode: str
    directions: List[CreativeDirection] = Field(..., min_length=2, max_length=4)
    recommended_direction_id: str
    provenance: Dict[str, Any] = Field(default_factory=dict)


class PlanQualityScore(BaseModel):
    """Explainable quality evaluation metrics and validation report."""
    overall_score: float = Field(..., ge=0.0, le=100.0, description="Weighted composite score out of 100")
    passed: bool = Field(..., description="Whether the plan meets production quality thresholds")
    structural_validity: bool = Field(default=True, description="Whether the plan meets all structural schema and timing constraints")
    creative_quality_score: float = Field(default=85.0, ge=0.0, le=100.0, description="Creative excellence score (hook, progression, metaphor, visual)")
    factual_reliability_score: float = Field(default=100.0, ge=0.0, le=100.0, description="Factual integrity score penalizing unsupported claims")
    evidence_coverage_score: float = Field(default=100.0, ge=0.0, le=100.0, description="Percentage of claims backed by supplied brief evidence")
    scores: Dict[str, float] = Field(
        ...,
        description="Component scores: narrative_coherence, hook_strength, scene_progression, visual_relevance, metaphor_quality, brand_consistency, timing_accuracy, cta_relevance"
    )
    speaking_rate_wpm: float = Field(..., description="Calculated average narrator speaking rate")
    total_duration_seconds: float = Field(..., description="Sum of all scene durations in seconds")
    target_duration_seconds: float = Field(..., description="Target duration requested by user brief")
    duration_delta_seconds: float = Field(..., description="Absolute difference between target and total duration")
    warnings: List[str] = Field(default_factory=list, description="Actionable creative warnings")
    recommendations: List[str] = Field(default_factory=list, description="Actionable improvement suggestions")
    details: Dict[str, Any] = Field(default_factory=dict, description="Diagnostic analysis metrics")


class SceneRegenerateRequest(BaseModel):
    """Request model for selectively updating or regenerating an individual scene."""
    instructions: Optional[str] = Field(default=None, description="Specific feedback or instructions for this scene")
    metaphor_override: Optional[str] = Field(default=None, description="Direct override of the visual metaphor object")
    narration_override: Optional[str] = Field(default=None, description="Direct override of the voiceover script")
    title_override: Optional[str] = Field(default=None, description="Direct override of the scene title")
