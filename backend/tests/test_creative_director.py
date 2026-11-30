import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.app.schemas.creative import (
    CreativeBrief, CreativeDirection, SceneRegenerateRequest
)
from backend.app.schemas.project import ProjectCreate, BrandConfig
from backend.app.schemas.common import ProductionMode, AspectRatio
from backend.app.schemas.visual_dna import VisualDNAProfile
from backend.app.intelligence.visual_dna import VisualDNAService
from backend.app.creative.director import CreativeDirector
from backend.app.creative.metaphor_engine import MetaphorEngine
from backend.app.creative.providers.deterministic import DeterministicCreativeProvider
from backend.app.creative.providers.llm_adapter import LLMCreativeProvider
from backend.app.planning.validator import CreativePlanValidator
from backend.app.core.errors import ValidationError
from backend.app.rendering.legacy_adapter import LegacyPillowFFmpegAdapter


client = TestClient(app)


# --- 1. Mode A: Prompt-to-Video / Commercial Creation ---

@pytest.mark.asyncio
async def test_mode_a_commercial_creative_directions():
    brief = CreativeBrief(
        topic="Autonomous Micro-SaaS Invoicing",
        objective="commercial",
        target_audience="bootstrapped founders",
        platform="tiktok",
        aspect_ratio=AspectRatio.ratio_9_16,
        target_duration_seconds=30.0,
        tone="authoritative_fast_paced",
        call_to_action="Start your 14-day free trial",
        brand_identity=BrandConfig(
            primary_color="#10B981",
            accent_color="#6366F1",
            background_color="#090D16"
        ),
        creation_mode=ProductionMode.prompt_to_video
    )

    directions_resp = await CreativeDirector.generate_creative_directions(brief)
    assert len(directions_resp.directions) >= 2
    assert directions_resp.creation_mode == "prompt_to_video"

    # Verify meaningful differences between directions
    titles = [d.title for d in directions_resp.directions]
    assert len(set(titles)) == len(titles)
    archetypes = [d.archetype for d in directions_resp.directions]
    assert len(set(archetypes)) >= 2


@pytest.mark.asyncio
async def test_mode_a_production_plan_generation_and_timing():
    brief = CreativeBrief(
        topic="NextGen Vector Search",
        objective="product_launch",
        target_duration_seconds=30.0,
        call_to_action="Deploy with one click",
        brand_identity=BrandConfig(primary_color="#EC4899", accent_color="#3B82F6")
    )

    plan = await CreativeDirector.create_production_plan(brief)
    assert plan.plan_id.startswith("plan_")
    assert len(plan.storyboard) >= 4

    # Verify scene durations sum up to target duration
    total_scene_duration = sum(sc.duration for sc in plan.storyboard)
    assert abs(total_scene_duration - 30.0) <= 0.05
    assert abs(plan.actual_duration_seconds - 30.0) <= 0.05

    # Verify start and end times are continuous
    for i in range(len(plan.storyboard)):
        sc = plan.storyboard[i]
        if i == 0:
            assert sc.start_time == 0.0
        else:
            prev_sc = plan.storyboard[i - 1]
            assert abs(sc.start_time - prev_sc.end_time) <= 0.05

    # Verify brand colors are utilized
    assert plan.storyboard[0].lighting.key_light == "#EC4899"


# --- 2. Mode B: Reference Video Reconstruction ---

@pytest.mark.asyncio
async def test_mode_b_reference_reconstruction_with_visual_dna():
    dna = VisualDNAService.create_default_profile(name="Reference Edutainment Profile")
    dna.color_palette.primary = "#38BDF8"
    dna.color_palette.accent = "#F43F5E"
    dna.color_palette.background = "#0B0F19"
    dna.scene_durations.average_scene_duration = 5.0

    brief = CreativeBrief(
        topic="Decentralized Database Sharding",
        target_duration_seconds=30.0,
        creation_mode=ProductionMode.reference_reconstruction,
        reference_dna=dna,
        call_to_action="Follow for part 2"
    )

    directions_resp = await CreativeDirector.generate_creative_directions(brief, dna=dna)
    assert len(directions_resp.directions) >= 2
    assert any("reconstruction" in d.direction_id or "dna" in d.direction_id for d in directions_resp.directions)

    # Select the faithful DNA reconstruction direction
    selected_dir = directions_resp.directions[0]
    plan = await CreativeDirector.create_production_plan(brief, direction=selected_dir, dna=dna)

    assert plan.creation_mode == "reference_reconstruction"
    # Ensure reference palette is reflected in lighting and objects
    assert plan.storyboard[0].lighting.key_light == "#38BDF8"
    assert plan.storyboard[0].background.color_hex == "#0B0F19"
    total_scene_duration = sum(sc.duration for sc in plan.storyboard)
    assert total_scene_duration > 0
    assert abs(total_scene_duration - 30.0) <= 0.05


# --- 3. Visual Metaphor Intelligence & Semantic Mapping ---

def test_metaphor_intelligence_semantic_matching():
    # Finance / wealth
    m_money = MetaphorEngine.select_metaphor("The company grew revenue to 10 billion dollars in profit.")
    assert "money" in m_money.concept.lower() or "finance" in m_money.concept.lower()
    assert m_money.visual_object in ("stacked_gold_bars_and_physical_cash", "fluctuating_financial_ticker_meter")
    assert MetaphorEngine.get_legacy_metaphor_keyword(m_money) == "coins"

    # Security / firewall / vault
    m_sec = MetaphorEngine.select_metaphor("Zero-trust encryption and authentication firewall protecting against breach.")
    assert "security" in m_sec.concept.lower()
    assert m_sec.visual_object in ("reinforced_vault_door_with_rotary_lock", "energy_mesh_defensive_shield")
    assert MetaphorEngine.get_legacy_metaphor_keyword(m_sec) in ("door", "shield")

    # Cloud / server / infrastructure
    m_server = MetaphorEngine.select_metaphor("Backend datacenter clusters hosting scalable microservices.")
    assert "infrastructure" in m_server.concept.lower() or "cloud" in m_server.concept.lower()
    assert m_server.visual_object in ("illuminated_server_rack_blade", "distributed_database_cylinder_matrix")
    assert MetaphorEngine.get_legacy_metaphor_keyword(m_server) == "server"

    # Data packets / network stream
    m_data = MetaphorEngine.select_metaphor("Low-latency network packet transmission across optical fibers.")
    assert "data" in m_data.concept.lower() or "network" in m_data.concept.lower()
    assert m_data.visual_object in ("pulsing_fiber_optic_data_packets", "interconnected_mesh_constellation")
    assert MetaphorEngine.get_legacy_metaphor_keyword(m_data) == "packets"

    # Time urgency / speed
    m_time = MetaphorEngine.select_metaphor("Zero-latency instantaneous countdown with tight deadline.")
    assert "time" in m_time.concept.lower() or "speed" in m_time.concept.lower()
    assert m_time.visual_object in ("precision_split_second_chronometer", "speedometer_redline_gauge")
    assert MetaphorEngine.get_legacy_metaphor_keyword(m_time) == "target"

    # AI / neural
    m_ai = MetaphorEngine.select_metaphor("Neural networks and autonomous agent reasoning model weights.")
    assert "ai" in m_ai.concept.lower() or "automation" in m_ai.concept.lower()
    assert m_ai.visual_object in ("neural_synapse_core_reactor", "automated_assembly_pipeline_conduit")


# --- 4. Stable Scene IDs & Selective Scene Regeneration ---

@pytest.mark.asyncio
async def test_stable_scene_ids_and_selective_regeneration():
    brief = CreativeBrief(topic="Autonomous DevOps", target_duration_seconds=30.0)
    plan = await CreativeDirector.create_production_plan(brief)

    # Check stable IDs
    expected_ids = [f"sc_{i+1:02d}" for i in range(len(plan.storyboard))]
    actual_ids = [sc.scene_id for sc in plan.storyboard]
    assert actual_ids == expected_ids

    # Regenerate scene 2
    scene_to_regen = "sc_02"
    orig_scene_1_narration = plan.storyboard[0].narration
    orig_scene_3_narration = plan.storyboard[2].narration

    updated_sc = await CreativeDirector.regenerate_individual_scene(
        scene_id=scene_to_regen,
        plan=plan,
        request=SceneRegenerateRequest(
            instructions="Focus heavily on physical vault security door locking against cyber attacks",
            metaphor_override="titanium_reinforced_vault_door"
        ),
        brief=brief
    )

    assert updated_sc.scene_id == "sc_02"
    assert updated_sc.metaphor_detail.visual_object == "titanium_reinforced_vault_door"
    assert "vault" in updated_sc.metaphor_detail.rationale.lower()
    # Confirm other scenes were untouched
    assert plan.storyboard[0].narration == orig_scene_1_narration
    assert plan.storyboard[2].narration == orig_scene_3_narration
    # Confirm duration remained aligned
    total_dur = sum(sc.duration for sc in plan.storyboard)
    assert abs(total_dur - 30.0) <= 0.05


# --- 5. Quality Evaluation & Validation Metrics ---

@pytest.mark.asyncio
async def test_quality_evaluation_and_validation():
    brief = CreativeBrief(
        topic="Algorithmic Trading Systems",
        target_duration_seconds=30.0,
        call_to_action="Follow for Day 2"
    )
    plan = await CreativeDirector.create_production_plan(brief)

    quality = CreativeDirector.evaluate_plan(plan, brief=brief)
    assert quality.overall_score >= 75.0
    assert quality.passed is True
    assert "narrative_coherence" in quality.scores
    assert "hook_strength" in quality.scores
    assert "metaphor_quality" in quality.scores
    assert "timing_accuracy" in quality.scores
    assert quality.speaking_rate_wpm >= 110.0
    assert quality.speaking_rate_wpm <= 180.0

    # Test Validation rejects duration mismatch
    plan.storyboard[0].duration = 20.0  # alters total duration significantly
    with pytest.raises(ValidationError) as exc_info:
        CreativePlanValidator.validate_plan_structure(plan, target_duration=30.0)
    assert "Total scene durations" in str(exc_info.value)


# --- 6. Provider Architecture & Safe Fallback ---

@pytest.mark.asyncio
async def test_llm_adapter_graceful_fallback():
    # LLMCreativeProvider should transparently and safely fall back to DeterministicCreativeProvider
    adapter = LLMCreativeProvider()
    brief = CreativeBrief(topic="Zero-Knowledge Proofs", target_duration_seconds=30.0)

    directions = await adapter.generate_directions(brief)
    assert len(directions) >= 2

    plan = await adapter.generate_production_plan(brief, directions[0])
    assert plan.plan_id.startswith("plan_")
    assert plan.provenance["provider"] == "deterministic_local_engine"


# --- 7. Existing Legacy Pillow Renderer Compatibility ---

@pytest.mark.asyncio
async def test_legacy_renderer_accepts_creative_director_plan():
    """Confirms that LegacyPillowFFmpegAdapter can consume the generated production plan seamlessly."""
    brief = CreativeBrief(topic="Distributed Systems", target_duration_seconds=15.0)
    plan = await CreativeDirector.create_production_plan(brief)

    renderer = LegacyPillowFFmpegAdapter()
    assert renderer.engine_name == "legacy_pillow_ffmpeg"

    # Check that plan fields expected by legacy adapter are present and valid
    assert plan.storyboard[0].lighting.key_light.startswith("#")
    assert plan.creative_direction.topic == "Distributed Systems"
    assert len(plan.storyboard) >= 3
    for sc in plan.storyboard:
        assert sc.title
        assert sc.narration
        assert sc.metaphor in ("door", "shield", "server", "packets", "terminal", "target", "coins", "chains")


# --- 8. API Integration & Project Persistence ---

def test_api_creative_endpoints_lifecycle():
    # 1. Create project
    proj_resp = client.post("/api/projects", json={
        "name": "Creative Director Test Proj",
        "brand_config": {
            "primary_color": "#8B5CF6",
            "accent_color": "#F59E0B",
            "background_color": "#0B0D14"
        }
    })
    assert proj_resp.status_code == 201
    proj_data = proj_resp.json()
    proj_id = proj_data["project_id"]

    # 2. Get directions via project endpoint
    dir_resp = client.post(f"/api/projects/{proj_id}/creative/directions", json={
        "topic": "Micro-Frontend Architecture",
        "target_duration_seconds": 30.0,
        "call_to_action": "Star on GitHub"
    })
    assert dir_resp.status_code == 200
    dir_data = dir_resp.json()
    assert len(dir_data["directions"]) >= 2
    recommended_dir = dir_data["directions"][0]

    # 3. Generate and persist plan
    plan_resp = client.post(f"/api/projects/{proj_id}/creative/plan", json={
        "brief": {
            "topic": "Micro-Frontend Architecture",
            "target_duration_seconds": 30.0,
            "call_to_action": "Star on GitHub"
        },
        "direction": recommended_dir
    })
    assert plan_resp.status_code == 201
    plan_data = plan_resp.json()
    assert plan_data["project_id"] == proj_id
    assert len(plan_data["storyboard"]) >= 4

    # 4. Retrieve saved plan
    get_plan_resp = client.get(f"/api/projects/{proj_id}/creative/plan")
    assert get_plan_resp.status_code == 200
    saved_plan = get_plan_resp.json()
    assert saved_plan["plan_id"] == plan_data["plan_id"]

    # 5. Regenerate an individual scene
    regen_resp = client.post(
        f"/api/projects/{proj_id}/creative/plan/scenes/sc_01/regenerate",
        json={"instructions": "Focus on high-speed modular bundle delivery"}
    )
    assert regen_resp.status_code == 200
    regen_scene = regen_resp.json()
    assert regen_scene["scene_id"] == "sc_01"

    # 6. Evaluate project plan
    eval_resp = client.post(f"/api/projects/{proj_id}/creative/plan/evaluate")
    assert eval_resp.status_code == 200
    eval_data = eval_resp.json()
    assert eval_data["overall_score"] > 70.0
    assert eval_data["passed"] is True


# --- Task 03.1 Creative Intelligence Correction Tests ---

@pytest.mark.asyncio
async def test_brief_differentiation_commercial_vs_explainer_vs_financial_vs_brand():
    """
    Verifies that changing brief topic, objective, audience, and CTA produces
    meaningfully different scripts, scene content, and creative directions.
    """
    # 1. Product Commercial Brief
    commercial_brief = CreativeBrief(
        topic="Ergonomic Split Keyboard",
        prompt="A split mechanical keyboard designed with thumb clusters and tenting for programmers with wrist strain.",
        objective="product_launch",
        target_audience="software engineers",
        tone="professional",
        call_to_action="Order your launch edition today",
        creation_mode=ProductionMode.prompt_to_video
    )
    comm_dirs = await CreativeDirector.generate_creative_directions(commercial_brief)
    comm_plan = await CreativeDirector.create_production_plan(commercial_brief, direction=comm_dirs.directions[0])

    # 2. Educational Technology Explainer Brief
    explainer_brief = CreativeBrief(
        topic="Database Sharding Architecture",
        prompt="Explaining horizontal partitioning, hash rings, and routing queries across database nodes without bottlenecks.",
        objective="educational",
        target_audience="backend architects",
        tone="educational",
        call_to_action="Save this system design guide",
        creation_mode=ProductionMode.prompt_to_video
    )
    expl_dirs = await CreativeDirector.generate_creative_directions(explainer_brief)
    expl_plan = await CreativeDirector.create_production_plan(explainer_brief, direction=expl_dirs.directions[0])

    # 3. Financial Advertisement Brief
    financial_brief = CreativeBrief(
        topic="Portfolio Rebalancing Engine",
        prompt="Automated portfolio rebalancing algorithm that controls asset drift and preserves target allocations.",
        objective="lead_generation",
        target_audience="high net worth investors",
        tone="authoritative",
        call_to_action="Schedule a private consultation with our advisors",
        creation_mode=ProductionMode.prompt_to_video
    )
    fin_dirs = await CreativeDirector.generate_creative_directions(financial_brief)
    fin_plan = await CreativeDirector.create_production_plan(financial_brief, direction=fin_dirs.directions[0])

    # 4. Brand Awareness Campaign Brief
    brand_brief = CreativeBrief(
        topic="Zero-Trust Identity Infrastructure",
        prompt="A manifesto on why perimeter security is obsolete and why every request must be cryptographically verified.",
        objective="brand_awareness",
        target_audience="enterprise security teams",
        tone="cinematic",
        call_to_action="Join the zero-trust community",
        creation_mode=ProductionMode.prompt_to_video
    )
    brand_dirs = await CreativeDirector.generate_creative_directions(brand_brief)
    brand_plan = await CreativeDirector.create_production_plan(brand_brief, direction=brand_dirs.directions[0])

    # Verify Directions are Brief-Aware and Archetypally Distinct
    assert any("commercial" in d.direction_id or "launch" in d.direction_id for d in comm_dirs.directions)
    assert any("explainer" in d.direction_id or "architecture" in d.direction_id for d in expl_dirs.directions)
    assert any("finance" in d.direction_id or "wealth" in d.direction_id for d in fin_dirs.directions)
    assert any("brand" in d.direction_id or "manifesto" in d.direction_id for d in brand_dirs.directions)

    # Verify Hooks are genuinely distinct and topic-relevant
    assert "keyboard" in comm_plan.script.hook.lower() or "wrist" in comm_plan.script.hook.lower()
    assert "database" in expl_plan.script.hook.lower() or "shard" in expl_plan.script.hook.lower()
    assert "portfolio" in fin_plan.script.hook.lower() or "asset" in fin_plan.script.hook.lower()
    assert "perimeter" in brand_plan.script.hook.lower() or "identity" in brand_plan.script.hook.lower() or "security" in brand_plan.script.hook.lower()

    # Verify CTAs match the user brief's exact objective
    assert "order" in comm_plan.script.cta.lower() or "launch" in comm_plan.script.cta.lower()
    assert "guide" in expl_plan.script.cta.lower() or "design" in expl_plan.script.cta.lower()
    assert "consultation" in fin_plan.script.cta.lower() or "advisor" in fin_plan.script.cta.lower()
    assert "community" in brand_plan.script.cta.lower() or "zero-trust" in brand_plan.script.cta.lower()

    # Verify scripts are not generic copies
    assert comm_plan.script.full_narration != expl_plan.script.full_narration
    assert expl_plan.script.full_narration != fin_plan.script.full_narration
    assert fin_plan.script.full_narration != brand_plan.script.full_narration

    # Verify metaphors within each plan do not repeat the exact same object
    for plan in [comm_plan, expl_plan, fin_plan, brand_plan]:
        objects = [sc.metaphor_detail.visual_object for sc in plan.storyboard if sc.metaphor_detail]
        assert len(objects) == len(set(objects)), f"Detected duplicate metaphor object in plan: {objects}"


@pytest.mark.asyncio
async def test_reference_reconstruction_distinguishes_measured_dna_from_creative_interpretation():
    """
    Verifies that reference reconstruction directions clearly distinguish
    measured Visual DNA characteristics from creative interpretations.
    """
    dna = VisualDNAService.create_default_profile(name="Measured Dark Minimalist")
    dna.color_palette.primary = "#00FFCC"
    dna.color_palette.accent = "#FF007F"
    dna.audio_characteristics.pacing_wpm = 160
    dna.scene_durations.average_scene_duration = 5.5

    brief = CreativeBrief(
        topic="Distributed Consensus Engines",
        creation_mode=ProductionMode.reference_reconstruction,
        reference_dna=dna,
        target_duration_seconds=30.0
    )

    directions_resp = await CreativeDirector.generate_creative_directions(brief, dna=dna)
    directions = directions_resp.directions
    assert len(directions) >= 2

    # Verify measured vs interpretation distinction in directions
    baseline_dir = next((d for d in directions if "measured" in d.direction_id or "faithful" in d.direction_id), None)
    assert baseline_dir is not None
    assert "measured" in baseline_dir.title.lower() or "baseline" in baseline_dir.title.lower()
    assert "dna" in baseline_dir.concept.lower() or "reference" in baseline_dir.concept.lower()
    assert "dna" in baseline_dir.why_it_fits.lower() or "measured" in baseline_dir.why_it_fits.lower()

    plan = await CreativeDirector.create_production_plan(brief, direction=baseline_dir, dna=dna)
    assert plan.storyboard[0].lighting.key_light == "#00FFCC"


@pytest.mark.asyncio
async def test_weak_and_incomplete_briefs_handling():
    """
    Verifies that minimal and incomplete briefs generate coherent plans without crashing,
    using appropriately cautious language without inventing capabilities.
    """
    # Bare minimum brief: only topic provided
    minimal_brief = CreativeBrief(topic="Quantum Cryptography")
    assert minimal_brief.objective == "educational"
    assert minimal_brief.prompt is None
    assert minimal_brief.prompt is None

    directions_resp = await CreativeDirector.generate_creative_directions(minimal_brief)
    assert len(directions_resp.directions) >= 2

    plan = await CreativeDirector.create_production_plan(minimal_brief)
    assert plan.plan_id.startswith("plan_")
    assert len(plan.storyboard) >= 3

    # Check that hook and narration are relevant to quantum cryptography
    assert "cryptography" in plan.script.hook.lower() or "quantum" in plan.script.hook.lower()
    assert not any(phrase in plan.script.full_narration.lower() for phrase in [
        "zero fluff", "throughput multiplies", "error rates drop to zero"
    ])

    # Evaluate quality of plan generated from minimal brief
    quality = CreativeDirector.evaluate_plan(plan, brief=minimal_brief)
    assert quality.passed is True
    assert quality.overall_score >= 70.0


@pytest.mark.asyncio
async def test_provider_transparency_and_provenance_integrity():
    """
    Verifies that provenance accurately identifies provider, determinism,
    external call status, and fallback occurrence without false AI claims.
    """
    # 1. Deterministic Provider directly
    det_provider = DeterministicCreativeProvider()
    brief = CreativeBrief(topic="Cloud Cost Optimization")
    det_plan = await det_provider.generate_production_plan(brief, (await det_provider.generate_directions(brief))[0])

    assert det_plan.provenance["actual_provider_used"] == "deterministic_creative_provider"
    assert det_plan.provenance["is_deterministic"] is True
    assert det_plan.provenance["external_model_called"] is False
    assert det_plan.provenance["fallback_occurred"] is False
    assert "without external model calls" in det_plan.provenance["notes"]

    # 2. LLM Adapter without active LLM
    llm_adapter = LLMCreativeProvider()
    llm_plan = await llm_adapter.generate_production_plan(brief, (await llm_adapter.generate_directions(brief))[0])

    assert llm_plan.provenance["adapter"] == "llm_creative_adapter"
    assert llm_plan.provenance["actual_provider_used"] == "deterministic_creative_provider"
    assert llm_plan.provenance["is_deterministic"] is True
    assert llm_plan.provenance["external_model_called"] is False
    assert llm_plan.provenance["fallback_occurred"] is False

    # 3. CreativeDirectionsResponse Provenance
    dir_resp = await CreativeDirector.generate_creative_directions(brief)
    assert dir_resp.provenance["actual_provider_used"] == "deterministic_creative_provider"
    assert dir_resp.provenance["is_deterministic"] is True
    assert dir_resp.provenance["external_model_called"] is False


@pytest.mark.asyncio
async def test_quality_evaluation_penalizes_creative_defects():
    """
    Verifies that the validator's eight-dimension scoring rubric penalizes:
    - Generic narration
    - Repeated scene metaphors
    - Unsupported factual claims
    - CTA mismatches
    """
    brief = CreativeBrief(
        topic="High Frequency Trading",
        call_to_action="Join the algorithmic trading discord"
    )
    clean_plan = await CreativeDirector.create_production_plan(brief)
    clean_score = CreativeDirector.evaluate_plan(clean_plan, brief=brief)
    assert clean_score.overall_score >= 80.0

    # Defect 1: Generic hook and unsupported factual claims
    defective_plan = clean_plan.model_copy(deep=True)
    defective_plan.script.hook = "Here is how you actually master High Frequency Trading starting from zero with zero fluff."
    defective_plan.storyboard[0].narration = defective_plan.script.hook
    defective_plan.storyboard[1].narration = "Our engine guarantees 100% uptime, throughput multiplies by 10x, and error rates drop to zero."
    defective_plan.script.full_narration = " ".join([sc.narration for sc in defective_plan.storyboard])

    hook_penalized_score = CreativeDirector.evaluate_plan(defective_plan, brief=brief)
    assert hook_penalized_score.scores["hook_strength"] < clean_score.scores["hook_strength"]
    assert hook_penalized_score.scores["narrative_coherence"] < clean_score.scores["narrative_coherence"]
    assert any("generic" in w.lower() for w in hook_penalized_score.warnings)
    assert any("unsupported" in w.lower() or "guarantee" in w.lower() for w in hook_penalized_score.warnings)

    # Defect 2: Repeated metaphors across all scenes
    repeated_meta_plan = clean_plan.model_copy(deep=True)
    for sc in repeated_meta_plan.storyboard:
        sc.metaphor = "coins"
        if sc.metaphor_detail:
            sc.metaphor_detail.visual_object = "golden_coin_stack"

    meta_penalized_score = CreativeDirector.evaluate_plan(repeated_meta_plan, brief=brief)
    assert meta_penalized_score.scores["metaphor_quality"] < clean_score.scores["metaphor_quality"]
    assert any("repetition" in w.lower() or "repeated" in w.lower() or "variety" in w.lower() for w in meta_penalized_score.warnings)

    # Defect 3: CTA mismatch
    cta_mismatched_plan = clean_plan.model_copy(deep=True)
    cta_mismatched_plan.script.cta = "Buy some unrelated sneakers right now"
    cta_mismatched_plan.storyboard[-1].narration = "Buy some unrelated sneakers right now. Click here."

    cta_penalized_score = CreativeDirector.evaluate_plan(cta_mismatched_plan, brief=brief)
    assert cta_penalized_score.scores["cta_relevance"] < clean_score.scores["cta_relevance"]
    assert any("call-to-action" in w.lower() or "cta" in w.lower() for w in cta_penalized_score.warnings)


def test_metaphor_contextual_selection_and_repetition_avoidance():
    """
    Verifies that MetaphorEngine selects contextually grounded physical objects,
    explains their rationale, and avoids repeating previously used objects.
    """
    # 1. Billing context
    billing_meta = MetaphorEngine.select_metaphor(
        text="Managing recurring subscription revenue and payment reconciliation",
        topic="Billing Pipeline",
        narrative_beat="hook"
    )
    assert billing_meta.concept == "Money And Finance"
    assert billing_meta.visual_object in ["stacked_gold_bars_and_physical_cash", "golden_coin_stack", "vault_door", "credit_card_chip", "price_tag", "shopping_cart"]
    assert len(billing_meta.rationale) > 10

    # 2. Avoid repetition when selecting next scene's metaphor
    used = [billing_meta.visual_object]
    second_meta = MetaphorEngine.select_metaphor(
        text="Synchronizing transaction ledgers and processing checkout events",
        topic="Billing Pipeline",
        narrative_beat="core_mechanism",
        previously_used_objects=used
    )
    assert second_meta.visual_object != billing_meta.visual_object
    assert second_meta.visual_object not in used
