"""
Task 03.2.1 regression tests: claim provenance integrity and factual validation.
"""
import json
import pytest
from pydantic import ValidationError as PydanticValidationError

from backend.app.schemas.creative import (
    CreativeBrief, ClaimMetadata, ClaimCategory, ClaimVerificationStatus, SceneRegenerateRequest,
)
from backend.app.schemas.production_plan import ProductionPlanSchema
from backend.app.schemas.scene import SceneSchema, SceneTypography
from backend.app.creative.director import CreativeDirector
from backend.app.creative.providers.deterministic import DeterministicCreativeProvider
from backend.app.creative.providers.llm_adapter import LLMCreativeProvider, ExternalRequestNotInitiatedError
from backend.app.planning.claims import ClaimAuditor


PAYSYNC = dict(
    topic="PaySync Invoicing",
    prompt="A mobile payments app for freelancers.",
    objective="product_launch",
    target_audience="freelance designers",
    call_to_action="Download PaySync today",
)


async def _plan(**kw):
    brief = CreativeBrief(**kw)
    plan = await CreativeDirector.create_production_plan(brief)
    return brief, plan


# ---------------------------------------------------------------------------
# Fake external clients (test doubles that are genuinely invoked)
# ---------------------------------------------------------------------------
class _FailingAfterSendClient:
    provider_name = "fake_external_llm"

    def __init__(self):
        self.calls = 0

    async def generate_directions(self, brief, dna=None):
        self.calls += 1
        raise TimeoutError("request timed out after 5000ms")

    async def generate_production_plan(self, brief, direction, dna=None, project_id=None):
        self.calls += 1
        raise TimeoutError("request timed out after 5000ms")

    async def regenerate_scene(self, scene_id, plan, request, brief=None):
        self.calls += 1
        raise TimeoutError("request timed out after 5000ms")


class _NotInitiatedClient(_FailingAfterSendClient):
    async def generate_production_plan(self, brief, direction, dna=None, project_id=None):
        raise ExternalRequestNotInitiatedError("API key not configured")


class _SucceedingClient(_FailingAfterSendClient):
    async def generate_production_plan(self, brief, direction, dna=None, project_id=None):
        self.calls += 1
        return await DeterministicCreativeProvider().generate_production_plan(brief, direction, dna, project_id)


# ---------------------------------------------------------------------------
# 1. Provider provenance states
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_simulated_external_failure_never_claims_real_api_call():
    adapter = LLMCreativeProvider(simulate_external_failure=True)
    brief = CreativeBrief(topic="Realtime Data Streaming")
    directions = await adapter.generate_directions(brief)
    plan = await adapter.generate_production_plan(brief, directions[0])

    for prov in (adapter.last_directions_provenance, plan.provenance):
        assert prov["external_model_called"] is False
        assert prov["failure_simulated"] is True
        assert prov["actual_provider_used"] == "deterministic_creative_provider"
        assert prov["is_deterministic"] is True
    assert plan.provenance["external_provider_configured"] is False


@pytest.mark.asyncio
async def test_no_configured_provider_reports_deterministic_without_call():
    adapter = LLMCreativeProvider()
    brief = CreativeBrief(topic="Realtime Data Streaming")
    plan = await adapter.generate_production_plan(brief, (await adapter.generate_directions(brief))[0])
    assert adapter.has_active_llm is False
    assert plan.provenance["external_model_called"] is False
    assert plan.provenance["fallback_occurred"] is False
    assert plan.provenance["failure_simulated"] is False
    assert plan.provenance["actual_provider_used"] == "deterministic_creative_provider"


@pytest.mark.asyncio
async def test_initiated_external_failure_reports_call_and_actual_fallback_provider():
    client = _FailingAfterSendClient()
    adapter = LLMCreativeProvider(external_client=client)
    brief = CreativeBrief(topic="Realtime Data Streaming")
    directions = await adapter.generate_directions(brief)
    plan = await adapter.generate_production_plan(brief, directions[0])

    assert client.calls == 2  # the client really was invoked
    assert plan.provenance["external_model_called"] is True
    assert plan.provenance["fallback_occurred"] is True
    assert plan.provenance["actual_provider_used"] == "deterministic_creative_provider"
    assert plan.provenance["external_provider_name"] == "fake_external_llm"
    assert "timed out" in plan.provenance["fallback_reason"]


@pytest.mark.asyncio
async def test_failure_before_request_initiated_reports_no_call():
    adapter = LLMCreativeProvider(external_client=_NotInitiatedClient())
    brief = CreativeBrief(topic="Realtime Data Streaming")
    direction = (await DeterministicCreativeProvider().generate_directions(brief))[0]
    plan = await adapter.generate_production_plan(brief, direction)
    assert plan.provenance["external_model_called"] is False
    assert plan.provenance["fallback_occurred"] is True
    assert "before a request was initiated" in plan.provenance["fallback_reason"]


@pytest.mark.asyncio
async def test_successful_external_call_identifies_external_provider():
    client = _SucceedingClient()
    adapter = LLMCreativeProvider(external_client=client)
    brief = CreativeBrief(topic="Realtime Data Streaming")
    direction = (await DeterministicCreativeProvider().generate_directions(brief))[0]
    plan = await adapter.generate_production_plan(brief, direction)
    assert client.calls == 1
    assert plan.provenance["external_model_called"] is True
    assert plan.provenance["actual_provider_used"] == "fake_external_llm"
    assert plan.provenance["is_deterministic"] is False
    assert plan.provenance["fallback_occurred"] is False


@pytest.mark.asyncio
async def test_directions_response_reports_adapter_provenance():
    from backend.app.creative.providers import factory
    original = factory.get_creative_provider
    adapter = LLMCreativeProvider(simulate_external_failure=True)
    try:
        import backend.app.creative.director as director_mod
        director_mod.get_creative_provider = lambda: adapter
        resp = await CreativeDirector.generate_creative_directions(CreativeBrief(topic="Realtime Data Streaming"))
    finally:
        director_mod.get_creative_provider = original
    assert resp.provenance["external_model_called"] is False
    assert resp.provenance["failure_simulated"] is True
    assert resp.provenance["actual_provider_used"] == "deterministic_creative_provider"


# ---------------------------------------------------------------------------
# 2. Strongly typed claim schema
# ---------------------------------------------------------------------------
def test_invalid_claim_category_and_status_rejected():
    with pytest.raises(PydanticValidationError):
        ClaimMetadata(claim_text="x", claim_category="totally_made_up")
    with pytest.raises(PydanticValidationError):
        ClaimMetadata(claim_text="x", verification_status="probably_true")
    with pytest.raises(PydanticValidationError):
        SceneSchema(scene_id="s", title="t", narration="n", claims=[{"claim_text": "x", "source_type": "vibes"}])
    with pytest.raises(PydanticValidationError):
        c = ClaimMetadata(claim_text="x")
        c.verification_status = "trust_me"


def test_claim_schema_accepts_enums_and_stores_plain_values():
    c = ClaimMetadata(
        claim_text="x", claim_category=ClaimCategory.PRODUCT_FEATURE,
        source_type="user_brief_explicit", verification_status=ClaimVerificationStatus.USER_SUPPLIED,
    )
    assert c.claim_category == "product_feature"
    assert c.is_material is True
    assert json.loads(c.model_dump_json())["verification_status"] == "user_supplied"
    # Defaults are honest: an unlabelled claim is unverified, not user-supplied.
    d = ClaimMetadata(claim_text="y")
    assert d.verification_status == "unverified"


@pytest.mark.asyncio
async def test_existing_production_plans_remain_readable():
    brief, plan = await _plan(**PAYSYNC)

    restored = ProductionPlanSchema(**json.loads(plan.model_dump_json()))
    assert all(isinstance(c, ClaimMetadata) for c in restored.claims)

    # Task 03.2-era plan: claims stored with the old field set
    legacy = json.loads(plan.model_dump_json())
    for c in legacy["claims"]:
        c.pop("location", None)
        c.pop("supporting_evidence", None)
    legacy["storyboard"][0]["claims"] = [
        {"claim_text": legacy["storyboard"][0]["narration"], "claim_category": "hypothetical_example",
         "source_type": "hypothetical_example", "supporting_reference": "creative_license:narrative_context",
         "verification_status": "creative_license", "confidence": 0.95}
    ]
    assert ProductionPlanSchema(**legacy).storyboard[0].claims[0].claim_category == "hypothetical_example"

    # Pre-03.2 plan with no claims at all, and a bare-string legacy claim
    pre = json.loads(plan.model_dump_json())
    pre.pop("claims")
    for sc in pre["storyboard"]:
        sc.pop("claims")
    pre["storyboard"][1]["claims"] = ["Some untyped legacy claim"]
    loaded = ProductionPlanSchema(**pre)
    assert loaded.claims == []
    assert loaded.storyboard[1].claims[0].verification_status == "unverified"
    assert CreativeDirector.evaluate_plan(loaded, brief=brief).structural_validity is True


# ---------------------------------------------------------------------------
# 3. Claim classification follows the text
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_factual_narration_not_labelled_hypothetical_automatically():
    brief, plan = await _plan(**PAYSYNC)
    for c in plan.claims:
        if c.claim_category == "hypothetical_example":
            assert ClaimAuditor.has_hypothetical_framing(c.claim_text)

    hyp = ClaimAuditor.classify_sentence("Imagine a freelancer chasing three late payments.", brief, origin="hypothetical")
    assert hyp.claim_category == "hypothetical_example"
    fact = ClaimAuditor.classify_sentence("Freelancers lose hours tracking payments.", brief, origin="hypothetical")
    assert fact.claim_category != "hypothetical_example"

    plan.storyboard[0].claims.append(ClaimMetadata(
        claim_text=plan.storyboard[0].narration, claim_category="hypothetical_example",
        source_type="hypothetical_example", verification_status="creative_license",
    ))
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert any(i["kind"] == "factual_text_labelled_hypothetical" for i in q.details["provenance_issues"])
    assert q.passed is False


@pytest.mark.asyncio
async def test_inferred_claim_cannot_be_marked_user_supplied():
    brief, plan = await _plan(**PAYSYNC)
    for c in plan.claims:
        if c.source_type == "user_brief_inferred":
            assert c.verification_status not in ("user_supplied", "verified")

    plan.storyboard[1].claims.append(ClaimMetadata(
        claim_text=plan.storyboard[1].narration, claim_category="general_statement",
        source_type="user_brief_inferred", supporting_reference="brief.topic", verification_status="user_supplied",
    ))
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    kinds = {i["kind"] for i in q.details["provenance_issues"]}
    assert "inferred_marked_user_supplied" in kinds
    assert "user_supplied_without_evidence" in kinds


@pytest.mark.asyncio
async def test_topic_name_is_not_evidence_for_unstated_feature():
    brief = CreativeBrief(**PAYSYNC)
    # 'Invoicing' is in the topic, but the brief never says the app automates invoicing.
    claim = ClaimAuditor.classify_sentence("PaySync Invoicing provides automated invoicing.", brief)
    assert claim.verification_status == "flagged_unsupported"
    assert claim.claim_category == "product_feature"
    assert ClaimAuditor.find_support("PaySync Invoicing provides automated invoicing.", brief) is None

    _, plan = await _plan(**PAYSYNC)
    plan.storyboard[2].claims.append(ClaimMetadata(
        claim_text="PaySync Invoicing provides automated invoicing.", claim_category="product_feature",
        source_type="user_brief_explicit", supporting_reference="brief.topic", verification_status="user_supplied",
    ))
    plan.storyboard[2].narration += " PaySync Invoicing provides automated invoicing."
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert any(i["kind"] == "topic_used_as_evidence" for i in q.details["provenance_issues"])
    assert q.passed is False


# ---------------------------------------------------------------------------
# 4/5. The validator inspects actual claims everywhere; coverage is meaningful
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_unsupported_product_capabilities_detected():
    brief, plan = await _plan(**PAYSYNC)
    clean = CreativeDirector.evaluate_plan(plan, brief=brief)
    plan.storyboard[2].narration = (
        "PaySync Invoicing sends tax-compliant receipts, integrates with Stripe and QuickBooks, "
        "and handles automated reconciliation."
    )
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    kinds = {d["kind"] for m in q.details["material_claims"] if not m["supported"] for d in m["detections"]}
    assert "product_capability" in kinds
    assert "product_integration" in kinds
    assert any("Unsupported product capability" in w for w in q.warnings)
    assert any("Stripe" in w for w in q.warnings)
    assert q.factual_reliability_score < clean.factual_reliability_score - 30
    assert q.passed is False


@pytest.mark.asyncio
async def test_unsupported_claims_in_on_screen_text_detected():
    brief, plan = await _plan(**PAYSYNC)
    plan.storyboard[2].typography.append(SceneTypography(text="Automated Tax Receipts", role="callout"))
    plan.storyboard[3].typography.append(SceneTypography(text="100% Secure", role="badge"))
    plan.storyboard[3].title = "Trusted by 10,000+ customers"
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    locs = [loc for m in q.details["material_claims"] if not m["supported"] for loc in m["locations"]]
    assert any("typography:callout" in loc for loc in locs)
    assert any("typography:badge" in loc for loc in locs)
    assert any(loc.endswith(":title") for loc in locs)
    assert q.passed is False


@pytest.mark.asyncio
async def test_unsupported_claims_in_script_hook_beats_and_cta_detected():
    brief, plan = await _plan(**PAYSYNC)
    plan.script.hook = "PaySync Invoicing is HIPAA compliant."
    plan.script.beats[1].narration = "Rated #1 by freelancers everywhere."
    plan.script.cta = "Get guaranteed returns with PaySync."
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    locs = {loc for m in q.details["material_claims"] if not m["supported"] for loc in m["locations"]}
    assert "script.hook" in locs
    assert any(l.startswith("script.beat_02") for l in locs)
    assert "script.cta" in locs


@pytest.mark.asyncio
async def test_claims_marked_verified_without_evidence_are_flagged():
    brief, plan = await _plan(**PAYSYNC)
    plan.storyboard[3].narration = "Freelancers get paid twice as fast."
    plan.storyboard[3].claims = [ClaimMetadata(
        claim_text="Freelancers get paid twice as fast.", claim_category="performance_metric",
        source_type="verified_evidence", supporting_reference="brief.verified_claims[0]",
        verification_status="verified",
    )]
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert any(i["kind"] == "verified_without_evidence" for i in q.details["provenance_issues"])
    assert q.passed is False

    brief2 = CreativeBrief(**{**PAYSYNC, "verified_claims": ["Freelancers get paid twice as fast"]})
    q2 = CreativeDirector.evaluate_plan(plan, brief=brief2)
    assert not any(i["kind"] == "verified_without_evidence" for i in q2.details["provenance_issues"])


@pytest.mark.asyncio
async def test_evidence_coverage_decreases_when_claims_lack_support():
    brief = CreativeBrief(**{**PAYSYNC, "explicit_features": ["Instant payment links", "Offline mode"]})
    plan = await CreativeDirector.create_production_plan(brief)
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert q.details["evidence_coverage_applicable"] is True
    assert q.evidence_coverage_score == 100.0

    plan.storyboard[3].narration = "PaySync Invoicing offers automated bookkeeping. It also syncs with your bank via Plaid."
    q2 = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert q2.details["material_claim_count"] > q.details["material_claim_count"]
    assert q2.evidence_coverage_score < q.evidence_coverage_score
    expected = round(100 * q2.details["supported_material_claim_count"] / q2.details["material_claim_count"], 1)
    assert q2.evidence_coverage_score == expected


@pytest.mark.asyncio
async def test_coverage_not_automatic_100_when_scanner_finds_no_keywords():
    # A product claim with no risky keyword still counts and still needs evidence.
    brief, plan = await _plan(**PAYSYNC)
    plan.storyboard[3].narration = "PaySync Invoicing manages your whole business."
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert q.evidence_coverage_score < 100.0
    assert q.passed is False


@pytest.mark.asyncio
async def test_strong_visual_plan_is_not_automatically_factually_reliable():
    brief, plan = await _plan(**PAYSYNC)
    plan.storyboard[2].narration = "PaySync Invoicing is SOC 2 Type II certified with end-to-end encryption."
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert q.scores["visual_relevance"] >= 90.0
    assert q.factual_reliability_score < 70.0
    assert q.passed is False
    assert set(q.details["score_dimensions"]) == {
        "structural_validity", "creative_quality", "factual_reliability", "evidence_coverage"
    }


# ---------------------------------------------------------------------------
# 6. Templates invent no capabilities; explicit features remain usable
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_mobile_payments_brief_does_not_invent_billing_features():
    brief, plan = await _plan(**PAYSYNC)
    text = " ".join(
        [plan.script.full_narration] + [t.text for sc in plan.storyboard for t in sc.typography]
    ).lower()
    for invented in ["automated invoicing", "invoice tracking", "tax receipt", "reconcil", "payment integration",
                     "payment request", "webhook", "consolidat", "centralized invoicing"]:
        assert invented not in text, invented
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert q.details["material_claim_count"] >= 1
    assert q.evidence_coverage_score == 100.0
    assert "is a mobile payments app for freelancers" in plan.script.full_narration


DOMAIN_BRIEFS = [
    dict(topic="LedgerLoop", prompt="A billing tool for subscription businesses."),
    dict(topic="ShardKit", prompt="A database storage product."),
    dict(topic="Allocate", prompt="A portfolio app for investors."),
    dict(topic="ShipIt", prompt="A devops platform for kubernetes teams."),
    dict(topic="Gatekeep", prompt="A security platform for identity."),
    dict(topic="ModelOps Hub", prompt="An AI platform for machine learning teams."),
    dict(topic="Frameworks Studio", prompt="A design tool for video creators."),
    dict(topic="StrideWell", prompt="A fitness app for busy parents."),
    dict(topic="Halo Camera", prompt="A camera device for creators."),
    dict(topic="Nimbus", prompt=None),
]


@pytest.mark.asyncio
@pytest.mark.parametrize("objective", ["product_launch", "educational", "brand_awareness"])
async def test_all_domain_templates_make_no_unsupported_claims(objective):
    for kw in DOMAIN_BRIEFS:
        brief = CreativeBrief(objective=objective, call_to_action="Learn more", **kw)
        for direction in await DeterministicCreativeProvider().generate_directions(brief):
            plan = await DeterministicCreativeProvider().generate_production_plan(brief, direction)
            q = CreativeDirector.evaluate_plan(plan, brief=brief)
            assert q.details["provenance_issues"] == [], (kw["topic"], objective, q.details["provenance_issues"])
            assert all(m["supported"] for m in q.details["material_claims"]), (kw["topic"], objective, q.details["material_claims"])
            assert q.factual_reliability_score == 100.0
            for c in plan.claims:
                if c.claim_category in ("product_feature", "product_integration"):
                    assert c.supporting_reference and c.supporting_reference != "brief.topic"
                    assert c.verification_status in ("user_supplied", "verified")


@pytest.mark.asyncio
async def test_valid_explicit_features_remain_usable():
    brief = CreativeBrief(
        topic="PaySync Invoicing", prompt="A mobile payments app for freelancers.", objective="product_launch",
        explicit_features=["Automated invoicing", "Stripe integration"], call_to_action="Download PaySync today",
    )
    plan = await CreativeDirector.create_production_plan(brief)
    narr = plan.script.full_narration.lower()
    assert "automated invoicing" in narr and "stripe integration" in narr

    feature_claims = [c for c in plan.claims if c.claim_category in ("product_feature", "product_integration")]
    assert any(c.supporting_reference == "brief.explicit_features[0]" and c.supporting_evidence == "Automated invoicing"
               for c in feature_claims)
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert q.factual_reliability_score == 100.0
    assert q.passed is True
    plan.storyboard[3].narration = "PaySync Invoicing handles automated invoicing and connects through its Stripe integration."
    q2 = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert all(m["supported"] for m in q2.details["material_claims"])


@pytest.mark.asyncio
async def test_creative_metaphors_allowed_without_being_product_claims():
    brief, plan = await _plan(**PAYSYNC)
    metaphor_claims = [c for c in plan.claims if c.claim_category == "creative_metaphor"]
    assert len(metaphor_claims) == len(plan.storyboard)
    assert all(c.verification_status == "creative_license" for c in metaphor_claims)

    figurative = "Chasing late payments is like a leaky bucket you keep refilling."
    plan.storyboard[1].narration = figurative
    plan.storyboard[1].claims.append(ClaimAuditor.classify_sentence(figurative, brief, origin="metaphor"))
    assert plan.storyboard[1].claims[-1].claim_category == "creative_metaphor"
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert not any(m["text"] == figurative for m in q.details["material_claims"])
    assert not any(i["claim_text"] == figurative for i in q.details["provenance_issues"])

    plan.storyboard[1].claims.append(ClaimMetadata(
        claim_text="PaySync Invoicing is unhackable.", claim_category="creative_metaphor",
        source_type="creative_interpretation", verification_status="creative_license",
    ))
    q2 = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert any(i["kind"] == "metaphor_contains_material_claim" for i in q2.details["provenance_issues"])


@pytest.mark.asyncio
async def test_user_cta_wording_is_not_an_integration_claim():
    brief, plan = await _plan(topic="Micro-Frontend Architecture", call_to_action="Star on GitHub")
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert q.passed is True
    assert not any("Github" in w for w in q.warnings)


@pytest.mark.asyncio
async def test_scene_regeneration_rebuilds_claims_from_new_text():
    brief, plan = await _plan(**PAYSYNC)
    await CreativeDirector.regenerate_individual_scene(
        "sc_04", plan, SceneRegenerateRequest(narration_override="PaySync Invoicing automates tax filing."), brief=brief,
    )
    sc = next(s for s in plan.storyboard if s.scene_id == "sc_04")
    narr_claims = [c for c in sc.claims if c.location == "narration"]
    assert [c.claim_text for c in narr_claims] == ["PaySync Invoicing automates tax filing."]
    assert narr_claims[0].verification_status == "flagged_unsupported"
    assert plan.script.beats[3].narration == sc.narration
    assert plan.quality_report.passed is False
