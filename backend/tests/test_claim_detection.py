"""
Task 03.2.2 regression tests: broader unsupported-assertion detection, claim
record reconciliation and whole-plan auditing.

Detection is heuristic. These tests pin down the behaviour it guarantees; they do
not imply complete factual verification.
"""
import copy
import pytest

from backend.app.schemas.creative import CreativeBrief, ClaimMetadata
from backend.app.schemas.scene import SceneTypography
from backend.app.creative.director import CreativeDirector
from backend.app.planning.claims import ClaimAuditor
from backend.app.planning.validator import CreativePlanValidator


PAYSYNC = dict(
    topic="PaySync Invoicing",
    prompt="A mobile payments app for freelancers.",
    objective="product_launch",
    target_audience="freelance designers",
    call_to_action="Download PaySync today",
)


def _brief(**over):
    return CreativeBrief(**{**PAYSYNC, **over})


async def _plan(**over):
    brief = _brief(**over)
    return brief, await CreativeDirector.create_production_plan(brief)


def _status(text, brief=None, **kw):
    return ClaimAuditor.classify_sentence(text, brief or _brief(), **kw)


def _flagged(text, brief=None):
    c = _status(text, brief)
    return c.verification_status == "flagged_unsupported", c


async def _inject(plan, scene_idx, sentence, brief, record=True):
    """Add a sentence to a scene's narration, script beat and full narration, with an honest record."""
    sc = plan.storyboard[scene_idx]
    sc.narration = f"{sc.narration} {sentence}"
    plan.script.beats[scene_idx].narration = sc.narration
    plan.script.full_narration = " ".join(s.narration for s in plan.storyboard)
    if record:
        rec = ClaimAuditor.classify_sentence(sentence, brief, location="narration")
        sc.claims.append(rec)
        plan.claims.append(rec)
    return CreativeDirector.evaluate_plan(plan, brief=brief)


def _unsupported_kinds(q):
    return {d["kind"] for m in q.details["material_claims"] if not m["supported"] for d in m["detections"]}


# ---------------------------------------------------------------------------
# 1. Superiority / market-leading claims, in many wordings
# ---------------------------------------------------------------------------
SUPERIORITY = [
    "PaySync Invoicing is the best payments app for freelancers.",
    "PaySync outshines every alternative on the market.",
    "Nothing else comes close to PaySync Invoicing.",
    "PaySync Invoicing is faster than any competitor.",
    "It is the simplest way to get paid.",
    "PaySync Invoicing is the most advanced payments app available.",
    "The market-leading choice for creative professionals.",
    "Unlike other payment apps, PaySync gets it right.",
    "A world-class experience, second to none.",
]


@pytest.mark.parametrize("text", SUPERIORITY)
def test_unsupported_superiority_claims_flagged(text):
    flagged, c = _flagged(text)
    assert flagged, (text, c)
    assert c.claim_category in ("competitive_comparison", "product_feature", "product_integration")
    assert any(d.kind == "superiority" for d in ClaimAuditor.detect(text, _brief()))


@pytest.mark.asyncio
async def test_superiority_claim_blocks_plan():
    brief, plan = await _plan()
    q = await _inject(plan, 3, "PaySync Invoicing outshines every alternative on the market.", brief)
    assert "superiority" in _unsupported_kinds(q)
    assert any("superiority" in w for w in q.warnings)
    assert q.passed is False


def test_superiority_supported_by_verified_claim():
    brief = _brief(verified_claims=["Rated the best invoicing app of 2025 by Freelance Weekly"])
    c = _status("Rated the best invoicing app of 2025 by Freelance Weekly.", brief)
    assert c.verification_status == "verified"


# ---------------------------------------------------------------------------
# 2. Popularity / preference
# ---------------------------------------------------------------------------
POPULARITY = [
    "Loved by designers around the world.",
    "Thousands of freelancers already use PaySync.",
    "PaySync is the go-to app for creative professionals.",
    "Everyone is switching to PaySync Invoicing.",
    "Widely adopted across the creative industry.",
    "Customers rave about how easy it is.",
]


@pytest.mark.parametrize("text", POPULARITY)
def test_unsupported_popularity_claims_flagged(text):
    flagged, c = _flagged(text)
    assert flagged, (text, c)
    assert any(d.kind == "popularity" for d in ClaimAuditor.detect(text, _brief())), text


# ---------------------------------------------------------------------------
# 3. Audience-wide generalisations
# ---------------------------------------------------------------------------
AUDIENCE = [
    "Every freelancer struggles with late payments.",
    "Freelancers hate chasing clients for money.",
    "Nobody enjoys chasing invoices.",
    "Most designers lose track of what they are owed.",
    "All creative professionals need a better way to bill.",
    "Freelance designers waste their evenings on admin.",   # audience noun taken from target_audience
]


@pytest.mark.parametrize("text", AUDIENCE)
def test_unsupported_audience_wide_claims_flagged(text):
    flagged, c = _flagged(text)
    assert flagged, (text, c)
    assert any(d.kind == "audience_generalization" for d in ClaimAuditor.detect(text, _brief())), text
    assert c.claim_category in ("general_factual_assertion", "industry_statistic")


def test_hedged_audience_statement_is_not_flagged_but_stays_unverified():
    c = _status("Many freelancers can find payment tracking tedious.")
    assert c.verification_status == "unverified"
    assert c.claim_category not in ("general_factual_assertion",)


# ---------------------------------------------------------------------------
# 4. Technical assertions and capability claims without capability keywords
# ---------------------------------------------------------------------------
TECHNICAL = [
    "Microservices always improve deployment speed.",
    "Encryption makes data impossible to steal.",
    "Horizontal partitioning eliminates database bottlenecks.",
    "It is a proven fact that caching fixes latency.",
]


@pytest.mark.parametrize("text", TECHNICAL)
def test_unsupported_technical_assertions_flagged(text):
    brief = CreativeBrief(topic="Distributed Systems", objective="educational")
    flagged, c = _flagged(text, brief)
    assert flagged, (text, c)


KEYWORDLESS_CAPABILITY = [
    "PaySync Invoicing keeps your cash flowing.",
    "PaySync Invoicing gives you a clear view of every client.",
    "With PaySync, you never miss a payment.",
    "PaySync Invoicing has a built-in time tracker.",
    "PaySync turns unpaid work into paid work.",
    "It puts every client balance in one place.",
]


@pytest.mark.parametrize("text", KEYWORDLESS_CAPABILITY)
def test_capability_assertions_without_capability_keywords_flagged(text):
    flagged, c = _flagged(text)
    assert flagged, (text, c)
    assert c.claim_category in ("product_feature", "general_factual_assertion")


def test_technical_explanation_is_separate_category_and_unverified():
    brief = CreativeBrief(topic="Distributed Systems", objective="educational")
    c = ClaimAuditor.classify_sentence(
        "Horizontal partitioning splits data across independent nodes.", brief, origin="generated_concept"
    )
    assert c.claim_category == "technical_explanation"
    assert c.verification_status == "unverified"
    assert c.warning_notes and "Unverified" in c.warning_notes


@pytest.mark.asyncio
async def test_unhedged_general_statements_carry_unverified_warning():
    brief, plan = await _plan()
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert q.details["unverified_statements"], "explanatory narration should be listed as unverified"
    assert any("unverified" in w for w in q.warnings)
    for c in plan.claims:
        if c.claim_category in ("general_statement", "technical_explanation"):
            assert c.verification_status == "unverified"


# ---------------------------------------------------------------------------
# 5. Industry statistics and established-fact framing
# ---------------------------------------------------------------------------
STATISTICS = [
    "Freelancers lose ten hours a week to admin.",
    "Over half of freelancers are paid late.",
    "Late payments cost the creative industry $50 billion a year.",
    "1 in 3 invoices is paid late.",
    "62% of invoices are paid after the due date.",
    "Freelancers wait 45 days on average to get paid.",
]


@pytest.mark.parametrize("text", STATISTICS)
def test_unsupported_industry_statistics_flagged(text):
    flagged, c = _flagged(text)
    assert flagged, (text, c)
    assert any(d.kind == "statistic" for d in ClaimAuditor.detect(text, _brief())), text


@pytest.mark.parametrize("text", [
    "Late payments are the leading cause of freelancer burnout.",
    "Studies show that freelancers wait weeks to get paid.",
    "According to industry data, invoices are paid late.",
    "Research proves that clear invoices get paid sooner.",
])
def test_established_fact_framing_flagged(text):
    flagged, c = _flagged(text)
    assert flagged, (text, c)
    assert c.claim_category in ("general_factual_assertion", "industry_statistic")


def test_statistic_supported_by_verified_claim_and_labels_ignored():
    brief = _brief(verified_claims=["62% of invoices are paid after the due date"])
    assert _status("62% of invoices are paid after the due date.", brief).verification_status == "verified"
    # Ordinal labels are not statistics
    assert not any(d.kind == "statistic" for d in ClaimAuditor.detect("Step 2: send the invoice.", brief))
    assert not any(d.kind == "statistic" for d in ClaimAuditor.detect("Follow for Day 2.", brief))


@pytest.mark.asyncio
async def test_industry_assertion_is_not_harmless_because_it_is_not_a_product_feature():
    brief, plan = await _plan()
    q = await _inject(plan, 1, "Late payments are the leading cause of freelancer burnout.", brief)
    assert "established_fact" in _unsupported_kinds(q)
    assert q.passed is False


# ---------------------------------------------------------------------------
# 6/7/8. Claim records reconciled with actual content
# ---------------------------------------------------------------------------
def _issue_kinds(q):
    return {i["kind"] for i in q.details["provenance_issues"]}


@pytest.mark.asyncio
async def test_generated_plans_have_consistent_records():
    brief, plan = await _plan()
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert q.details["provenance_issues"] == []
    assert q.passed is True


@pytest.mark.asyncio
async def test_claim_record_not_matching_its_stated_location():
    brief, plan = await _plan()
    sc = plan.storyboard[2]
    rec = next(c for c in sc.claims if c.location == "narration")
    moved = rec.model_copy(update={"location": "typography:title"})
    sc.claims = [moved if c is rec else c for c in sc.claims]
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert "claim_location_mismatch" in _issue_kinds(q)
    assert q.passed is False


@pytest.mark.asyncio
async def test_stale_claim_record_flagged():
    brief, plan = await _plan()
    sc = plan.storyboard[2]
    sc.claims.append(ClaimMetadata(
        claim_text="PaySync Invoicing is a mobile payments app for freelancers that files taxes.",
        claim_category="product_feature", source_type="user_brief_explicit",
        supporting_reference="brief.prompt", supporting_evidence="A mobile payments app for freelancers",
        verification_status="user_supplied", location="narration",
    ))
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert "stale_claim_record" in _issue_kinds(q)


@pytest.mark.asyncio
async def test_duplicate_claim_record_flagged():
    brief, plan = await _plan()
    sc = plan.storyboard[2]
    sc.claims.append(copy.deepcopy(next(c for c in sc.claims if c.location == "narration")))
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert "duplicate_claim_record" in _issue_kinds(q)


@pytest.mark.asyncio
async def test_claim_record_with_unrelated_supporting_evidence():
    brief, plan = await _plan(explicit_features=["Offline mode"])
    sentence = "PaySync Invoicing automatically files your quarterly taxes."
    sc = plan.storyboard[3]
    sc.narration = sentence
    plan.script.beats[3].narration = sentence
    plan.script.full_narration = " ".join(s.narration for s in plan.storyboard)
    rec = ClaimMetadata(
        claim_text=sentence, claim_category="product_feature", source_type="user_brief_explicit",
        supporting_reference="brief.explicit_features[0]", supporting_evidence="Offline mode",
        verification_status="user_supplied", location="narration",
    )
    sc.claims = [rec]
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    kinds = _issue_kinds(q)
    assert "unrelated_evidence" in kinds
    assert "user_supplied_without_evidence" in kinds
    assert q.passed is False
    ok, reason = ClaimAuditor.evidence_supports(sentence, brief, "brief.explicit_features[0]", "Offline mode")
    assert not ok and reason == "unrelated_evidence"


@pytest.mark.asyncio
async def test_supported_claim_with_wrong_evidence_reference_flagged():
    # The claim is genuinely supported by the prompt, but the record cites a
    # feature that says something else: provenance must still be correct.
    brief, plan = await _plan(explicit_features=["Offline mode"])
    sc = plan.storyboard[2]
    rec = next(c for c in sc.claims if c.supporting_reference == "brief.prompt")
    bad = rec.model_copy(update={"supporting_reference": "brief.explicit_features[0]",
                                 "supporting_evidence": "Offline mode"})
    sc.claims = [bad if c is rec else c for c in sc.claims]
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert "unrelated_evidence" in _issue_kinds(q)


@pytest.mark.asyncio
async def test_evidence_text_must_match_its_reference():
    brief, plan = await _plan(explicit_features=["Offline mode"])
    sc = plan.storyboard[2]
    rec = next(c for c in sc.claims if c.supporting_reference == "brief.prompt")
    bad = rec.model_copy(update={"supporting_evidence": "A mobile payments app with automated invoicing"})
    sc.claims = [bad if c is rec else c for c in sc.claims]
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert "evidence_reference_mismatch" in _issue_kinds(q)


@pytest.mark.asyncio
async def test_category_must_match_text():
    brief, plan = await _plan()
    sentence = "Thousands of freelancers already use PaySync."
    q = await _inject(plan, 3, sentence, brief, record=False)
    plan.storyboard[3].claims.append(ClaimMetadata(
        claim_text=sentence, claim_category="persuasive_opinion", source_type="creative_interpretation",
        verification_status="creative_license", location="narration",
    ))
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert "category_understates_claim" in _issue_kinds(q)


@pytest.mark.asyncio
async def test_claims_missing_from_structured_provenance():
    brief, plan = await _plan()
    q = await _inject(plan, 3, "PaySync Invoicing keeps your cash flowing.", brief, record=False)
    missing = [i for i in q.details["provenance_issues"] if i["kind"] == "claim_missing_from_provenance"]
    assert missing and missing[0]["claim_text"] == "PaySync Invoicing keeps your cash flowing."

    plan.storyboard[2].typography.append(SceneTypography(text="Trusted by 10,000 freelancers", role="callout"))
    q2 = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert any(i["kind"] == "claim_missing_from_provenance" and "Trusted" in i["claim_text"]
               for i in q2.details["provenance_issues"])


# ---------------------------------------------------------------------------
# 9. Every script field is audited, including full_narration
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_unsupported_assertion_inside_full_narration_detected():
    brief, plan = await _plan()
    plan.script.full_narration += " PaySync Invoicing is the most popular payments app in Europe."
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    hits = [m for m in q.details["material_claims"] if not m["supported"]]
    assert any("script.full_narration" in m["locations"] for m in hits)
    assert q.passed is False


@pytest.mark.asyncio
async def test_script_beat_titles_and_script_title_audited():
    brief, plan = await _plan()
    plan.script.title = "The #1 Invoicing App"
    plan.script.beats[1].title = "Used by 50,000 Freelancers"
    q = CreativeDirector.evaluate_plan(plan, brief=brief)
    locs = {loc for m in q.details["material_claims"] if not m["supported"] for loc in m["locations"]}
    assert "script.title" in locs
    assert any(l.endswith(":title") and l.startswith("script.") for l in locs)


@pytest.mark.asyncio
async def test_identical_text_in_many_locations_counted_once():
    brief, plan = await _plan()
    q0 = CreativeDirector.evaluate_plan(plan, brief=brief)
    q = await _inject(plan, 3, "Thousands of freelancers already use PaySync.", brief)
    hits = [m for m in q.details["material_claims"] if m["text"].startswith("Thousands")]
    assert len(hits) == 1
    assert {"sc_04:narration", "script.beat_04", "script.full_narration"} <= set(hits[0]["locations"])
    # One popularity penalty, not one per location
    assert q0.factual_reliability_score - q.factual_reliability_score == pytest.approx(20.0)



@pytest.mark.asyncio
async def test_text_units_include_all_script_and_scene_fields():
    brief, plan = await _plan()
    locs = {l for u in CreativePlanValidator._text_units(plan) for l in u["locations"]}
    assert "script.title" in locs and "script.hook" in locs and "script.cta" in locs
    assert "script.full_narration" in locs
    assert any(l.startswith("script.beat_") and l.endswith(":title") for l in locs)
    assert any(l.startswith("script.beat_") and not l.endswith(":title") for l in locs)
    for suffix in (":narration", ":title", ":badge", ":keyphrase", ":typography:title", ":typography:subtitle"):
        assert any(l.endswith(suffix) for l in locs), suffix


# ---------------------------------------------------------------------------
# 10/11. Legitimate subjective language and metaphors stay allowed
# ---------------------------------------------------------------------------
SUBJECTIVE = [
    "PaySync Invoicing is simple, calm and beautifully designed.",
    "We think you'll love how calm getting paid can feel.",
    "A calmer way to get paid.",
    "Getting paid should feel effortless.",
    "Freelance work deserves better tools.",
]


@pytest.mark.parametrize("text", SUBJECTIVE)
def test_legitimate_subjective_marketing_language_allowed(text):
    c = _status(text)
    assert c.verification_status != "flagged_unsupported", (text, c)
    assert c.claim_category == "persuasive_opinion"
    assert not ClaimAuditor.assess(text, _brief()).is_material


@pytest.mark.asyncio
async def test_subjective_language_does_not_block_plan():
    brief, plan = await _plan()
    q = await _inject(plan, 3, "PaySync Invoicing is simple, calm and beautifully designed.", brief)
    assert q.details["provenance_issues"] == []
    assert all(m["supported"] for m in q.details["material_claims"])
    assert q.passed is True


METAPHORS = [
    "Your inbox is a sea of unpaid invoices.",
    "Chasing late payments is like a leaky bucket you keep refilling.",
    "Cash flow is the heartbeat of a freelance business.",
    "Admin work is a treadmill that never stops.",
]


@pytest.mark.parametrize("text", METAPHORS)
def test_creative_metaphors_remain_valid(text):
    c = _status(text)
    assert c.claim_category == "creative_metaphor", (text, c)
    assert c.verification_status == "creative_license"
    assert not ClaimAuditor.assess(text, _brief()).is_material


@pytest.mark.asyncio
async def test_metaphor_in_plan_does_not_block():
    brief, plan = await _plan()
    q = await _inject(plan, 1, "Your inbox is a sea of unpaid invoices.", brief)
    assert q.passed is True


def test_hypothetical_examples_keep_illustrative_numbers():
    c = _status("Imagine finishing 3 projects and getting paid the same afternoon.")
    assert c.claim_category == "hypothetical_example"


def test_supplied_facts_and_cta_remain_supported():
    brief = _brief(explicit_features=["Instant payment links"])
    assert _status("PaySync Invoicing is a mobile payments app for freelancers.", brief).verification_status == "user_supplied"
    assert _status("It comes with instant payment links.", brief).verification_status == "user_supplied"
    assert _status("Download PaySync today.", brief, is_cta=True).claim_category == "call_to_action"
    # A supplied fact cannot be stretched with added content
    assert _flagged("PaySync Invoicing is a mobile payments app for freelancers that never loses a payment.", brief)[0]


def test_educational_subject_sentences_are_not_product_claims():
    brief = CreativeBrief(topic="Micro-Frontend Architecture", objective="educational")
    c = _status("At its core, Micro-Frontend Architecture comes down to a few principles.", brief)
    assert c.verification_status == "unverified"
    assert c.claim_category not in ("product_feature",)
