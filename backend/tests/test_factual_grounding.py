import pytest
from backend.app.schemas.creative import (
    CreativeBrief, CreativeDirection, PlanQualityScore,
    ClaimMetadata, ClaimCategory, ClaimSourceType, ClaimVerificationStatus
)
from backend.app.schemas.common import ProductionMode, AspectRatio
from backend.app.schemas.project import BrandConfig
from backend.app.schemas.visual_dna import VisualDNAProfile
from backend.app.intelligence.visual_dna import VisualDNAService
from backend.app.creative.director import CreativeDirector
from backend.app.creative.providers.deterministic import DeterministicCreativeProvider
from backend.app.creative.providers.llm_adapter import LLMCreativeProvider
from backend.app.planning.validator import CreativePlanValidator


# ---------------------------------------------------------------------------
# 1. Product commercial with limited product information
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_product_commercial_limited_product_info():
    """
    Verifies that a product commercial brief with limited information produces
    compelling, commercial copy WITHOUT inventing unstated features like
    automated tax receipts, webhooks, or 100% success rates.
    """
    brief = CreativeBrief(
        topic="PaySync Invoicing",
        prompt="A mobile payments app for freelancers.",
        objective="product_launch",
        target_audience="freelance designers",
        call_to_action="Download PaySync today"
    )

    directions_resp = await CreativeDirector.generate_creative_directions(brief)
    direction = directions_resp.directions[0]
    plan = await CreativeDirector.create_production_plan(brief, direction=direction)

    all_narration = plan.script.full_narration.lower()

    # Must NOT invent unmentioned capabilities or domain assumptions
    assert "tax-compliant receipts" not in all_narration
    assert "tax receipt" not in all_narration
    assert "payment webhook" not in all_narration
    assert "stripe" not in all_narration
    assert "quickbooks" not in all_narration
    assert "100%" not in all_narration
    assert "eliminate manual bookkeeping" not in all_narration

    # Must remain commercially compelling and relevant
    assert "paysync" in plan.script.hook.lower() or "invoice" in plan.script.hook.lower() or "freelance" in plan.script.hook.lower()
    assert len(plan.storyboard) >= 3

    # Must have structured claim metadata
    assert len(plan.claims) > 0
    categories = {c.claim_category for c in plan.claims}
    assert "creative_metaphor" in categories
    # Task 03.2.1: hook/problem narration is classified by its text, not its scene role.
    # Factual narration without hypothetical framing must never be labelled hypothetical.
    hook_claims = [c for c in plan.storyboard[0].claims if c.location == "narration"]
    assert hook_claims and all(c.claim_category != "hypothetical_example" for c in hook_claims)
    assert all(c.verification_status == "unverified" for c in hook_claims)

    quality = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert quality.factual_reliability_score >= 90.0
    assert quality.passed is True


# ---------------------------------------------------------------------------
# 2. Finance advertisement with no supplied financial evidence
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_finance_advertisement_no_supplied_evidence():
    """
    Verifies that a financial advertisement without supplied historical evidence
    uses disciplined, compliant framing without promising returns or alpha.
    """
    brief = CreativeBrief(
        topic="Algorithmic Asset Allocation",
        prompt="A portfolio management app for tech professionals.",
        objective="lead_generation",
        target_audience="software engineers",
        call_to_action="Schedule a strategy review"
    )

    directions_resp = await CreativeDirector.generate_creative_directions(brief)
    plan = await CreativeDirector.create_production_plan(brief, direction=directions_resp.directions[0])

    all_narration = plan.script.full_narration.lower()

    # Must NOT invent returns, alpha, or risk-free guarantees
    assert "guaranteed" not in all_narration
    assert "10x" not in all_narration
    assert "double your returns" not in all_narration
    assert "risk-free" not in all_narration
    assert "eliminates risk" not in all_narration

    # Must use compliant, disciplined financial terminology
    assert any(w in all_narration for w in ["portfolio", "allocation", "drift", "disciplined", "systematic"])

    quality = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert quality.factual_reliability_score >= 90.0
    assert quality.passed is True


# ---------------------------------------------------------------------------
# 3. Technology explainer with unspecified technical capabilities
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_technology_explainer_unspecified_capabilities():
    """
    Verifies that a tech explainer explains fundamental principles
    without inventing unmentioned proprietary architectures or fake benchmark speeds.
    """
    brief = CreativeBrief(
        topic="Consensus Mechanisms",
        prompt="Explaining how distributed networks agree on state.",
        objective="educational",
        target_audience="backend developers",
        call_to_action="Explore distributed systems"
    )

    plan = await CreativeDirector.create_production_plan(brief)
    all_narration = plan.script.full_narration.lower()

    # Must NOT invent fake benchmark speeds or absolute claims
    assert "10x throughput" not in all_narration
    assert "sub-millisecond" not in all_narration
    assert "zero latency" not in all_narration
    assert "zero error" not in all_narration

    quality = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert quality.factual_reliability_score >= 90.0
    assert quality.passed is True


# ---------------------------------------------------------------------------
# 4. Brand campaign with no supplied performance statistics
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_brand_campaign_no_performance_statistics():
    """
    Verifies that a brand campaign maintains emotional resonance and purpose
    without hallucinating adoption numbers or unbacked statistics.
    """
    brief = CreativeBrief(
        topic="AeroStride Footwear",
        prompt="A sustainable running brand focused on eco-friendly athletic gear.",
        objective="brand_awareness",
        target_audience="runners and outdoor enthusiasts",
        call_to_action="Explore our story"
    )

    plan = await CreativeDirector.create_production_plan(brief)
    all_narration = plan.script.full_narration.lower()

    # Must NOT invent fake customer metrics or performance multipliers
    assert "10,000+" not in all_narration
    assert "99%" not in all_narration
    assert "world's #1" not in all_narration

    quality = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert quality.factual_reliability_score >= 90.0
    assert quality.passed is True


# ---------------------------------------------------------------------------
# 5. Reference reconstruction with a new subject
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_reference_reconstruction_with_new_subject():
    """
    Verifies that Mode B reference reconstruction with a new subject adapts
    measured Visual DNA characteristics while keeping topic claims factually grounded.
    """
    dna = VisualDNAService.create_default_profile(name="Reference Dark Studio")
    dna.color_palette.primary = "#00F0FF"
    dna.color_palette.accent = "#FF007F"
    dna.color_palette.background = "#050811"

    brief = CreativeBrief(
        topic="Edge Cache Mesh",
        prompt="An edge caching network for web applications.",
        creation_mode=ProductionMode.reference_reconstruction,
        reference_dna=dna,
        call_to_action="Learn about edge caching"
    )

    directions_resp = await CreativeDirector.generate_creative_directions(brief, dna=dna)
    plan = await CreativeDirector.create_production_plan(brief, direction=directions_resp.directions[0], dna=dna)

    all_narration = plan.script.full_narration.lower()
    assert "unhackable" not in all_narration
    assert "100% secure" not in all_narration
    assert "soc2" not in all_narration

    quality = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert quality.factual_reliability_score >= 90.0
    assert quality.passed is True


# ---------------------------------------------------------------------------
# 6. Brief containing explicit, supported product features
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_brief_containing_explicit_supported_features():
    """
    Verifies that when a user supplies explicit features, they are actively
    incorporated into the narrative and recognized as supported in claim provenance.
    """
    brief = CreativeBrief(
        topic="Ergonomic Split Keyboard",
        prompt="Custom ergonomic hardware.",
        explicit_features=[
            "Hot-swappable mechanical switches",
            "Dedicated thumb cluster modules"
        ],
        objective="product_launch",
        call_to_action="Order launch edition"
    )

    plan = await CreativeDirector.create_production_plan(brief)
    all_narration = plan.script.full_narration.lower()

    # The explicit features should be incorporated
    assert "hot-swappable mechanical switches" in all_narration or "switches" in all_narration

    # Claims should show explicit provenance
    explicit_claims = [c for c in plan.claims if c.source_type == ClaimSourceType.USER_BRIEF_EXPLICIT.value]
    assert len(explicit_claims) > 0

    # Validator recognizes them as supported and awards full reliability
    quality = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert quality.factual_reliability_score == 100.0
    assert quality.passed is True


# ---------------------------------------------------------------------------
# 7. Brief containing fabricated guarantees and compliance claims
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_brief_containing_fabricated_guarantees_and_compliance():
    """
    Verifies that fabricated guarantees, unverified compliance claims, and
    extreme multipliers are flagged by the validator and reduce reliability scores.
    """
    brief = CreativeBrief(
        topic="Cloud Security Platform",
        prompt="A cloud security monitoring tool.",
        objective="product_launch"
    )
    plan = await CreativeDirector.create_production_plan(brief)

    # Incur defects into narration
    plan.storyboard[0].narration = "Our platform guarantees 100% uptime with zero breach risk."
    plan.storyboard[1].narration = "We are fully SOC2 Type II certified and HIPAA compliant."
    plan.storyboard[2].narration = "Multiplies throughput by 10x with zero error."
    plan.script.full_narration = " ".join(sc.narration for sc in plan.storyboard)

    quality = CreativeDirector.evaluate_plan(plan, brief=brief)

    # Factual reliability must be severely penalized
    assert quality.factual_reliability_score < 50.0
    assert quality.overall_score < 60.0
    assert quality.passed is False

    # Check warnings
    warnings_text = " ".join(quality.warnings).lower()
    assert "100%" in warnings_text or "unsupported" in warnings_text or "guarantee" in warnings_text
    assert "soc2" in warnings_text or "hipaa" in warnings_text or "unverified" in warnings_text


# ---------------------------------------------------------------------------
# 8. Brief with insufficient information
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_brief_with_insufficient_information():
    """
    Verifies that a minimal or weak brief generates a safe, grounded plan
    without inventing fake domain facts or crashing.
    """
    brief = CreativeBrief(
        topic="NextGen App",
        prompt=None,
        call_to_action=None
    )

    plan = await CreativeDirector.create_production_plan(brief)
    assert plan.plan_id.startswith("plan_")
    assert len(plan.storyboard) >= 3

    # Ensure no fabricated domain assumptions were injected
    all_narration = plan.script.full_narration.lower()
    assert "soc2" not in all_narration
    assert "100%" not in all_narration
    assert "guaranteed" not in all_narration

    quality = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert quality.factual_reliability_score >= 80.0


# ---------------------------------------------------------------------------
# 9. Deterministic provider provenance
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_deterministic_provider_provenance():
    """
    Verifies that DeterministicCreativeProvider accurately reports itself
    as deterministic without claiming external AI calls.
    """
    provider = DeterministicCreativeProvider()
    brief = CreativeBrief(topic="Edge Computing Infrastructure")

    directions = await provider.generate_directions(brief)
    plan = await provider.generate_production_plan(brief, directions[0])

    assert plan.provenance["actual_provider_used"] == "deterministic_creative_provider"
    assert plan.provenance["is_deterministic"] is True
    assert plan.provenance["external_model_called"] is False
    assert plan.provenance["fallback_occurred"] is False
    assert "without external model calls" in plan.provenance["notes"]


# ---------------------------------------------------------------------------
# 10. External-provider fallback provenance
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_external_provider_fallback_provenance():
    """
    Verifies that when an external LLM call is simulated or fails, the adapter
    accurately documents fallback occurrence, actual provider, and fallback reason,
    without claiming a real external call was made.
    """
    adapter = LLMCreativeProvider(simulate_external_failure=True)
    brief = CreativeBrief(topic="Realtime Data Streaming")

    directions = await adapter.generate_directions(brief)
    plan = await adapter.generate_production_plan(brief, directions[0])

    assert plan.provenance["adapter"] == "llm_creative_adapter"
    assert plan.provenance["actual_provider_used"] == "deterministic_creative_provider"
    assert plan.provenance["is_deterministic"] is True
    # Task 03.2.1: a simulated failure never initiates a request, so it must not
    # report an external model call.
    assert plan.provenance["external_model_called"] is False
    assert plan.provenance["failure_simulated"] is True
    assert plan.provenance["fallback_occurred"] is True
    assert "simulated" in plan.provenance["fallback_reason"].lower()
    assert "no external request was initiated" in plan.provenance["fallback_reason"].lower()


# ---------------------------------------------------------------------------
# 11. Quality scoring when unsupported claims are present
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_quality_scoring_when_unsupported_claims_present():
    """
    Verifies that an otherwise structurally complete plan is heavily penalized
    and fails quality evaluation when unsupported material claims are introduced.
    """
    brief = CreativeBrief(
        topic="Algorithmic Trading Bot",
        prompt="Crypto trading algorithm.",
        call_to_action="Start trading"
    )
    plan = await CreativeDirector.create_production_plan(brief)

    # Inject unsupported financial guarantee
    plan.storyboard[0].narration = "Our algorithm guarantees 10x returns and 100% risk-free profit."
    plan.script.full_narration = " ".join(sc.narration for sc in plan.storyboard)

    quality = CreativeDirector.evaluate_plan(plan, brief=brief)

    # Must be penalized significantly
    assert quality.factual_reliability_score < 60.0
    assert quality.overall_score < 60.0
    assert quality.passed is False
    assert any("unsupported" in w.lower() or "guarantee" in w.lower() for w in quality.warnings)


# ---------------------------------------------------------------------------
# 12. Quality scoring when the script is creative but factually grounded
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_quality_scoring_creative_but_factually_grounded():
    """
    Verifies that rich creative storytelling, physical metaphors, and persuasive
    commercial language achieve high overall scores when claims are grounded.
    """
    brief = CreativeBrief(
        topic="Distributed Database Partitioning",
        prompt="Horizontal partitioning for high-scale databases.",
        objective="educational",
        call_to_action="Save this system design guide"
    )
    plan = await CreativeDirector.create_production_plan(brief)

    quality = CreativeDirector.evaluate_plan(plan, brief=brief)

    # Creative scores must be strong
    assert quality.scores["hook_strength"] >= 75.0
    assert quality.scores["narrative_coherence"] >= 75.0
    assert quality.scores["metaphor_quality"] >= 75.0
    assert quality.scores["timing_accuracy"] >= 80.0

    # Factual reliability must be high
    assert quality.factual_reliability_score >= 90.0
    assert quality.overall_score >= 80.0
    assert quality.passed is True
    assert quality.structural_validity is True
