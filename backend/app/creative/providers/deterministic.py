import math
import re
import uuid
from typing import List, Dict, Any, Optional
from .base import CreativeGenerationProvider
from ...schemas.creative import (
    CreativeBrief, CreativeDirection, SceneRegenerateRequest, VisualMetaphorDetail,
    ClaimMetadata, ClaimCategory, ClaimSourceType, ClaimVerificationStatus
)
from ...schemas.production_plan import (
    ProductionPlanSchema, ProjectSettingsSummary, CreativeDirectionSummary,
    ProductionScript, ScriptBeat, AssetReference, AudioInstructions, RenderingSettings
)
from ...schemas.scene import (
    SceneSchema, SceneBackground, SceneObject, SceneTypography, SceneCamera,
    SceneLighting, SceneAnimation, SceneTransition, SceneAudioCue
)
from ...schemas.visual_dna import VisualDNAProfile
from ...schemas.common import ProductionMode
from ..metaphor_engine import MetaphorEngine
from ...planning.validator import CreativePlanValidator


class DeterministicCreativeProvider(CreativeGenerationProvider):
    """
    Brief-aware local creative generation engine that requires zero external API keys or paid services.
    Analyzes the complete creative brief (topic, prompt, objective, audience, platform, tone, CTA,
    brand identity, and reference DNA) to synthesize coherent, subject-specific production plans.
    """

    @staticmethod
    def _detect_domain(topic: str, prompt: Optional[str] = None) -> str:
        combined = f"{topic} {prompt or ''}".lower()
        domain_keywords = {
            "billing_fintech_saas": ["invoice", "invoicing", "billing", "payment", "subscription", "churn", "stripe", "checkout", "revenue", "accounting", "tax", "receivables"],
            "database_storage_systems": ["database", "sharding", "shard", "sql", "nosql", "query", "queries", "partition", "replication", "postgres", "redis", "mongodb", "storage"],
            "devops_infrastructure_cloud": ["devops", "kubernetes", "docker", "ci/cd", "pipeline", "deploy", "infrastructure", "terraform", "monitoring", "cluster", "aws", "cloud"],
            "security_auth_privacy": ["security", "auth", "oauth", "encryption", "firewall", "zero-trust", "breach", "audit", "vault", "permission", "identity", "cyber"],
            "ai_ml_automation": ["ai", "llm", "neural", "machine learning", "agent", "vector", "embedding", "model", "inference", "prompt", "nlp"],
            "finance_investing_trading": ["trading", "algorithmic", "stock", "portfolio", "rebalance", "capital", "wealth", "liquidity", "yield", "hedge", "asset"],
            "hardware_electronics_physical": ["keyboard", "hardware", "device", "camera", "wearable", "mechanical", "ergonomic", "switch", "display", "battery", "sensor"],
            "design_creative_media": ["video", "motion", "graphic", "design", "branding", "studio", "typography", "animation", "render", "creative"],
            "health_wellness_fitness": ["ergonomic", "posture", "workout", "fitness", "health", "wellness", "sleep", "strain", "muscle", "physical"]
        }
        for domain, kws in domain_keywords.items():
            if any(re.search(r'\b' + re.escape(kw) + r'\b', combined) for kw in kws):
                return domain
        return "general_technology"

    @staticmethod
    def _extract_prompt_features(prompt: Optional[str]) -> List[str]:
        if not prompt:
            return []
        parts = [p.strip() for p in re.split(r'[,;.]', prompt) if p.strip()]
        return [p for p in parts if len(p) > 5]

    async def generate_directions(
        self,
        brief: CreativeBrief,
        dna: Optional[VisualDNAProfile] = None
    ) -> List[CreativeDirection]:
        """
        Generates 2-3 meaningfully distinct creative directions deeply tailored to the brief and mode.
        """
        topic = brief.topic
        prompt_text = brief.prompt or ""
        obj = (brief.objective or "educational").lower()
        audience = brief.target_audience or "professionals and creators"
        platform = brief.platform.value if hasattr(brief.platform, "value") else str(brief.platform)
        tone = brief.tone or "authoritative_precise"
        cta = brief.call_to_action or "Learn more"

        is_mode_b = brief.creation_mode == ProductionMode.reference_reconstruction and dna is not None

        if is_mode_b:
            # Mode B: Reference Reconstruction directions distinguishing measured DNA from creative interpretations
            pacing = int(dna.audio_characteristics.pacing_wpm) if getattr(dna, 'audio_characteristics', None) and getattr(dna.audio_characteristics, 'pacing_wpm', None) else 150
            avg_dur = getattr(dna.scene_durations, "average_scene_duration", 6.0) if getattr(dna, "scene_durations", None) else 6.0
            density = dna.composition.visual_density.value if hasattr(dna.composition.visual_density, 'value') else getattr(dna.composition, 'visual_density', 'medium')
            palette_note = f"Primary {dna.color_palette.primary}, Accent {dna.color_palette.accent}, Background {dna.color_palette.background}"
            camera_style = getattr(dna.camera_movement, "panning_style", "static_with_micro_zooms") if getattr(dna, "camera_movement", None) else "static_with_micro_zooms"
            anim_speed = getattr(getattr(dna, 'animation_characteristics', None), 'motion_speed', 'fast')

            d1 = CreativeDirection(
                direction_id="dir_dna_measured_faithful",
                title="Measured Reference Reconstruction Baseline",
                concept=f"Faithful translation of measured reference DNA metrics directly applied to '{topic}'.",
                main_visual_approach=(
                    f"Measured Visual DNA Baseline: Preserves measured composition density ({density}), "
                    f"measured color palette ({palette_note}), and reference framing. Creative interpretation is strictly "
                    f"focused on mapping '{topic}' into these measured aesthetic parameters."
                ),
                narrative_approach=(
                    f"Calibrated to reference measured pacing ({pacing} WPM) and scene duration (~{avg_dur:.1f}s) "
                    f"structured for '{topic}' to reach {audience}."
                ),
                hook_strategy="High-contrast opening tension utilizing measured reference framing and punch-in zoom speed.",
                tone=brief.tone or "authoritative_precise",
                color_and_typography_direction=f"Faithful reference palette ({palette_note}) with measured system typography hierarchy.",
                motion_language=f"Replicates reference animation velocity ({anim_speed}) and camera motion ({camera_style}).",
                suggested_scene_structure=["measured_hook", "problem_framing", "core_mechanism", "verified_benefit", "concluding_cta"],
                why_it_fits="Distinguishes measured reference DNA characteristics from creative adaptation, maximizing faithful visual parity.",
                archetype="reference_dna_clone",
                pacing_wpm=pacing,
                estimated_scenes=max(3, min(7, len(dna.scenes) if getattr(dna, "scenes", None) else 5 or 5))
            )

            d2 = CreativeDirection(
                direction_id="dir_dna_kinetic_adaptation",
                title="DNA-Infused Kinetic Typography Adaptation",
                concept=f"Combines the reference color palette and transition profile with dynamic kinetic typography for '{topic}'.",
                main_visual_approach=(
                    f"Measured Characteristics: Adopts reference palette ({palette_note}) and contrast ratios. "
                    f"Creative Interpretation: Enlarges typography scale with dynamic spring reveals and modular HUD callout brackets."
                ),
                narrative_approach=f"High-tempo thesis statements calibrated for {platform} with punchy modular micro-beats for {audience}.",
                hook_strategy="Bold single-phrase tension revealing the core friction of manual workflows.",
                tone="urgent_high_energy",
                color_and_typography_direction=f"Deep backdrop ({dna.color_palette.background}) with intense {dna.color_palette.accent} typographic emphasis.",
                motion_language="Snappy spring ease-outs on every text line with rhythmic micro-whips matching reference cuts.",
                suggested_scene_structure=["kinetic_hook", "friction_reveal", "system_breakdown", "leverage_proof", "action_cta"],
                why_it_fits=f"Adapts measured reference palette into a high-retention format optimized for {platform}.",
                archetype="kinetic_typography_hybrid",
                pacing_wpm=min(170, pacing + 15),
                estimated_scenes=5
            )

            d3 = CreativeDirection(
                direction_id="dir_dna_isometric_deconstruction",
                title="DNA-Infused Dimensional System Teardown",
                concept=f"Translates measured reference motion rhythms into an isometric 3D architectural deconstruction of '{topic}'.",
                main_visual_approach=(
                    f"Measured Characteristics: Incorporates reference contrast and color balance ({palette_note}). "
                    f"Creative Interpretation: Replaces flat planes with an illuminated isometric grid and physical modular artifacts."
                ),
                narrative_approach=f"Step-by-step engineering walkthrough explaining the mechanical elegance of '{topic}' for {audience}.",
                hook_strategy="Camera sweeps down into an exploded isometric assembly revealing the underlying components.",
                tone="analytical_deep_dive",
                color_and_typography_direction=f"Dark canvas with {dna.color_palette.primary} primary conduits and {dna.color_palette.accent} callout badges.",
                motion_language="Smooth 3D orbit camera with sequential component drop-ins aligned to reference pacing.",
                suggested_scene_structure=["isometric_overview", "subsystem_breakdown", "pipeline_conduit", "resilience_check", "architecture_cta"],
                why_it_fits="Translates reference styling into tangible physical depth for technical concepts.",
                archetype="isometric_system_deconstruction",
                pacing_wpm=max(130, pacing - 10),
                estimated_scenes=5
            )

            return [d1, d2, d3]

        # Mode A: Brief-Aware Direction Generation
        brand = brief.brand_identity
        primary_hex = brand.primary_color if brand else "#FFB800"
        accent_hex = brand.accent_color if brand else "#00F0FF"
        bg_hex = brand.background_color if brand else "#0A0E17"
        brand_palette_desc = f"Brand primary ({primary_hex}), accent ({accent_hex}), dark canvas ({bg_hex})"

        domain = self._detect_domain(topic, prompt_text)

        # 1. Financial / Investment Objective or Domain
        if domain == "finance_investing_trading" or any(w in obj for w in ["financial", "finance", "invest", "trading", "capital"]):
            d1 = CreativeDirection(
                direction_id="dir_finance_capital_efficiency",
                title="Capital Efficiency & Quantitative Analysis",
                concept=f"Rigorous quantitative analysis breaking down the financial dynamics and risk-adjusted efficiency of '{topic}'.",
                main_visual_approach=f"Precision financial charts, corridor bands, and data ticker streams illuminated in {primary_hex} on {bg_hex}.",
                narrative_approach=f"Disciplined thesis exploring capital allocation, risk mitigation, and systematic execution for {audience}.",
                hook_strategy="Exposing the hidden volatility drag and portfolio drift that erodes compounding returns over time.",
                tone="authoritative_precise",
                color_and_typography_direction=f"Deep institutional navy canvas ({bg_hex}) with sharp {primary_hex} metric callouts.",
                motion_language="Subtle, measured camera transitions with steady metric counter animations.",
                suggested_scene_structure=["drift_risk_hook", "drawdown_analysis", "systematic_allocation", "risk_adjusted_outcome", "consultation_cta"],
                why_it_fits=f"Maintains compliance rigor, analytical sobriety, and professional trust for {audience}.",
                archetype="cinematic_commercial",
                pacing_wpm=135,
                estimated_scenes=5
            )
            d2 = CreativeDirection(
                direction_id="dir_finance_algorithmic_discipline",
                title="Algorithmic Discipline & Execution",
                concept=f"Visual breakdown of automated rules-based systems removing emotional bias from '{topic}'.",
                main_visual_approach=f"Clean modular logic pathways and automated threshold triggers highlighted in {accent_hex}.",
                narrative_approach=f"Contrasting emotional ad-hoc trading decisions with systematic rule-based execution for {audience}.",
                hook_strategy="Highlighting the measurable performance gap between emotional human timing and systematic rebalancing.",
                tone="analytical_deep_dive",
                color_and_typography_direction=f"Dark slate canvas with high-contrast emerald or gold execution signals.",
                motion_language="Synchronized circuit pulses unlocking sequential validation milestones.",
                suggested_scene_structure=["bias_hook", "emotional_drag", "automated_thresholds", "backtest_evidence", "protocol_cta"],
                why_it_fits="Appeals to analytical investors seeking systematic downside protection.",
                archetype="high_contrast_saas_kinetic",
                pacing_wpm=145,
                estimated_scenes=5
            )
            d3 = CreativeDirection(
                direction_id="dir_finance_macro_landscape",
                title="Macro Strategic Landscape",
                concept=f"Big-picture strategic synthesis of macro capital movements and positioning around '{topic}'.",
                main_visual_approach=f"Panoramic isometric market sectors and interconnected capital flow vectors in {primary_hex}.",
                narrative_approach=f"Executive briefing on market structure shifts and long-term strategic positioning.",
                hook_strategy="Visualizing the fundamental divergence between legacy asset classes and emerging models.",
                tone="sophisticated_authoritative",
                color_and_typography_direction=f"Minimalist obsidian backdrop with metallic accent typography.",
                motion_language="Expansive wide camera orbits with gradual zoom focus onto focal assets.",
                suggested_scene_structure=["macro_divergence_hook", "capital_flow_shift", "structural_advantage", "allocation_framework", "briefing_cta"],
                why_it_fits="Positions the concept at an executive strategic tier.",
                archetype="minimalist_edutainment",
                pacing_wpm=140,
                estimated_scenes=5
            )
            return [d1, d2, d3]

        # 2. Commercial / Conversion Objective
        elif any(w in obj for w in ["commercial", "product", "conversion", "launch", "ad"]):
            d1 = CreativeDirection(
                direction_id="dir_commercial_pain_to_leverage",
                title="Problem-Led Commercial Showcase",
                concept=f"Direct conversion showcase positioning '{topic}' as the indispensable solution to operational friction for {audience}.",
                main_visual_approach=f"High-contrast spotlighting, clean product silhouettes, and illuminated callouts against {bg_hex}.",
                narrative_approach=f"Visceral agitation of manual friction, followed by immediate product workflow demonstration and decisive {cta}.",
                hook_strategy=f"Sharp opening tension targeting the immediate pain points {audience} face with traditional methods.",
                tone=tone or "sophisticated_authoritative",
                color_and_typography_direction=f"Polished dark canvas ({bg_hex}) with {primary_hex} primary highlights and bold modern headers.",
                motion_language="Cinematic push-ins paired with crisp spring reveals on key product features.",
                suggested_scene_structure=["problem_hook", "friction_breakdown", "core_solution_reveal", "operational_proof", "conversion_cta"],
                why_it_fits=f"Engineered specifically for {platform} conversion, addressing {audience} with direct commercial clarity.",
                archetype="cinematic_commercial",
                pacing_wpm=145,
                estimated_scenes=5
            )
            d2 = CreativeDirection(
                direction_id="dir_modular_feature_teardown",
                title="High-Velocity Feature Teardown",
                concept=f"Rapid modular walkthrough demonstrating the concrete capabilities and build quality of '{topic}'.",
                main_visual_approach=f"Floating glassmorphism panels, interactive HUD overlays, and precision callouts highlighting {primary_hex}.",
                narrative_approach=f"Feature-by-feature teardown illustrating how {topic} streamlines complex workflows for {audience}.",
                hook_strategy="Side-by-side contrast between cumbersome manual setups and frictionless execution.",
                tone="urgent_cutting_edge",
                color_and_typography_direction=f"Deep matte graphite canvas with radiant {accent_hex} badges and technical sans typography.",
                motion_language="High-tempo snap transitions with synchronized audio-visual cues on every feature reveal.",
                suggested_scene_structure=["contrast_hook", "feature_teardown_1", "feature_teardown_2", "practical_benchmark", "direct_cta"],
                why_it_fits=f"Highlights specific functional advantages for technical evaluators and {audience}.",
                archetype="high_contrast_saas_kinetic",
                pacing_wpm=155,
                estimated_scenes=5
            )
            d3 = CreativeDirection(
                direction_id="dir_premium_craft_showcase",
                title="Architectural Precision & Craft Showcase",
                concept=f"Aspirational showcase emphasizing architectural craftsmanship, reliability, and long-term leverage of '{topic}'.",
                main_visual_approach=f"Moody ambient studio lighting, exploded physical assemblies, and tactile material textures against {bg_hex}.",
                narrative_approach=f"First-principles exploration of design intentionality, showing why {topic} sets a new standard for {audience}.",
                hook_strategy="Intimate macro reveal of the core physical or architectural component.",
                tone="authoritative_precise",
                color_and_typography_direction=f"Understated dark canvas with warm {primary_hex} key illumination and editorial typography.",
                motion_language="Deliberate sweeping orbital camera movement with silky decelerations.",
                suggested_scene_structure=["macro_hook", "design_intent", "mechanical_elegance", "durability_proof", "invitation_cta"],
                why_it_fits="Establishes tier-one premium credibility and trust with discerning buyers.",
                archetype="cinematic_commercial",
                pacing_wpm=135,
                estimated_scenes=5
            )
            return [d1, d2, d3]

        # 2. Educational / Tutorial / Explainer Objective
        elif any(w in obj for w in ["educational", "explainer", "tutorial", "learn"]):
            d1 = CreativeDirection(
                direction_id="dir_first_principles_explainer",
                title="First-Principles Conceptual Explainer",
                concept=f"High-retention tutorial explaining how '{topic}' works from ground zero without industry jargon for {audience}.",
                main_visual_approach=f"Crisp 2D vector diagrams, dock navigation badges, bracketed focal targets, and clean line-art against {bg_hex}.",
                narrative_approach=f"Systematic mental model progression: debunking initial assumptions and revealing the underlying mechanics.",
                hook_strategy=f"Counter-intuitive question challenging standard assumptions about {topic}.",
                tone=tone or "confident_mentorship",
                color_and_typography_direction=f"Deep slate background ({bg_hex}) with radiant {primary_hex} highlights and bold clean sans headers.",
                motion_language="Punchy spring animations, rhythmic cuts on syllables, and clean horizontal conduit wipes.",
                suggested_scene_structure=["curiosity_hook", "mental_model", "core_mechanism", "practical_application", "save_guide_cta"],
                why_it_fits=f"Maximizes retention and shares on {platform} for educational breakdowns aimed at {audience}.",
                archetype="minimalist_edutainment",
                pacing_wpm=150,
                estimated_scenes=5
            )
            d2 = CreativeDirection(
                direction_id="dir_systems_architecture_teardown",
                title="Systems Architecture Deep Dive",
                concept=f"Modular architectural teardown examining the data flow, protocols, and failure modes of '{topic}'.",
                main_visual_approach=f"Floating blueprint conduits, logical state machines, and illuminated node clusters accented with {accent_hex}.",
                narrative_approach=f"Step-by-step engineering protocol walking {audience} through the inner mechanics and trade-offs.",
                hook_strategy="Visualizing the catastrophic bottleneck of naive architectures under scale.",
                tone="analytical_deep_dive",
                color_and_typography_direction=f"Technical dark blueprint canvas with glowing {primary_hex} paths and monospaced callout chips.",
                motion_language="Smooth camera pans tracing data flow packets across logical boundaries.",
                suggested_scene_structure=["bottleneck_hook", "architecture_overview", "routing_protocol", "resilience_guarantee", "teardown_cta"],
                why_it_fits="Provides deep engineering credibility and actionable mental models for developers and architects.",
                archetype="isometric_system_deconstruction",
                pacing_wpm=140,
                estimated_scenes=5
            )
            d3 = CreativeDirection(
                direction_id="dir_rapid_insight_loop",
                title="Rapid Insight & Execution Loop",
                concept=f"High-velocity tutorial delivering actionable execution takeaways for '{topic}' in under 30 seconds.",
                main_visual_approach=f"Fast-paced kinetic cards, progressive checkmarks, and dynamic progress meters in {primary_hex}.",
                narrative_approach=f"Numbered key principles stripped of fluff, delivering pure actionable value directly to {audience}.",
                hook_strategy="Direct bold assertion exposing the exact mistake causing 90% of implementation failures.",
                tone="urgent_high_energy",
                color_and_typography_direction=f"Monochrome contrast canvas with energetic {accent_hex} focal highlights.",
                motion_language="Rapid snap-zooms and continuous forward motion keeping viewer eyes locked on screen.",
                suggested_scene_structure=["mistake_hook", "rule_one", "rule_two", "synthesis", "actionable_cta"],
                why_it_fits=f"Perfect for short-form retention curves on {platform}.",
                archetype="high_contrast_saas_kinetic",
                pacing_wpm=160,
                estimated_scenes=5
            )
            return [d1, d2, d3]

        # 4. Brand Awareness / Community Objective or Fallback
        else:
            d1 = CreativeDirection(
                direction_id="dir_brand_vision_manifesto",
                title="Brand Vision & Ethos Manifesto",
                concept=f"Compelling brand manifesto establishing the purpose, craftsmanship, and ethos behind '{topic}'.",
                main_visual_approach=f"Bold typography statements, atmospheric lighting, and iconic focal silhouettes reflecting {brand_palette_desc}.",
                narrative_approach=f"Emotional and conceptual anchor uniting {audience} around a shared philosophy and mission.",
                hook_strategy=f"A resonant declaration defining the core belief that drives '{topic}'.",
                tone=tone or "confident_mentorship",
                color_and_typography_direction=f"Signature brand canvas ({bg_hex}) with expressive typography in {primary_hex}.",
                motion_language="Fluid, rhythmic camera movement synced to pacing beats with impactful visual punctuation.",
                suggested_scene_structure=["manifesto_hook", "shared_struggle", "core_conviction", "tangible_manifestation", "community_cta"],
                why_it_fits=f"Creates memorable brand identity and emotional resonance on {platform} for {audience}.",
                archetype="cinematic_commercial",
                pacing_wpm=140,
                estimated_scenes=5
            )
            d2 = CreativeDirection(
                direction_id="dir_craft_and_culture_story",
                title="Behind-the-Scenes Craft Teardown",
                concept=f"Authentic exploration of the obsessive attention to detail and engineering standard in '{topic}'.",
                main_visual_approach=f"Macro inspections of design details, material finishes, and unpolished work-in-progress snapshots in {primary_hex}.",
                narrative_approach=f"Unfiltered narrative voice sharing the technical challenges overcome to build '{topic}'.",
                hook_strategy="Showcasing an unexpected microscopic design detail that changes everything.",
                tone="sophisticated_authoritative",
                color_and_typography_direction=f"Natural high-contrast palette with subtle {accent_hex} highlights.",
                motion_language="Steady handheld-feel camera drifts with organic tactile transitions.",
                suggested_scene_structure=["detail_hook", "unseen_friction", "engineering_decision", "resulting_standard", "connect_cta"],
                why_it_fits="Builds authenticity, defensibility, and word-of-mouth advocacy.",
                archetype="minimalist_edutainment",
                pacing_wpm=145,
                estimated_scenes=5
            )
            d3 = CreativeDirection(
                direction_id="dir_dynamic_movement_hybrid",
                title="Dynamic Kinetic Movement Showcase",
                concept=f"Energetic short-form narrative delivering rapid value and brand excitement for '{topic}'.",
                main_visual_approach=f"High-contrast motion graphics, kinetic typography, and snappy visual badges in {primary_hex}.",
                narrative_approach=f"Fast-paced celebration of velocity and modern workflow for {audience}.",
                hook_strategy="Punchy visual question challenging the traditional status quo.",
                tone="urgent_high_energy",
                color_and_typography_direction=f"Pure dark canvas with vibrant {accent_hex} accents.",
                motion_language="Dynamic snap cuts and directional wipes keeping viewer engagement peaked.",
                suggested_scene_structure=["status_quo_hook", "acceleration_spark", "feature_burst", "payoff_moment", "join_movement_cta"],
                why_it_fits=f"Optimized for organic discovery and social engagement on {platform}.",
                archetype="high_contrast_saas_kinetic",
                pacing_wpm=155,
                estimated_scenes=5
            )
            return [d1, d2, d3]

    async def generate_production_plan(
        self,
        brief: CreativeBrief,
        direction: CreativeDirection,
        dna: Optional[VisualDNAProfile] = None,
        project_id: Optional[str] = None
    ) -> ProductionPlanSchema:
        """
        Generates a complete, brief-aware, validated ProductionPlanSchema matching the brief and direction.
        """
        target_duration = brief.target_duration_seconds or 30.0
        pacing_wpm = direction.pacing_wpm or 150
        words_per_second = pacing_wpm / 60.0

        # Determine optimal scene count based on duration
        if target_duration <= 16.0:
            scene_count = 3
        elif target_duration <= 25.0:
            scene_count = 4
        elif target_duration <= 40.0:
            scene_count = 5
        elif target_duration <= 60.0:
            scene_count = 6
        else:
            scene_count = min(8, max(5, int(target_duration / 8.0)))

        # Calculate exact per-scene durations summing to target_duration exactly
        base_dur = round(target_duration / scene_count, 2)
        durations = [base_dur] * scene_count
        diff = round(target_duration - sum(durations), 2)
        durations[-1] = round(durations[-1] + diff, 2)

        # Brand or DNA color integration
        primary_color = "#FFB800"
        accent_color = "#00F0FF"
        bg_color = "#080B10"

        if brief.brand_identity:
            primary_color = brief.brand_identity.primary_color or primary_color
            accent_color = brief.brand_identity.accent_color or accent_color
            bg_color = brief.brand_identity.background_color or bg_color
        elif dna:
            primary_color = dna.color_palette.primary or primary_color
            accent_color = dna.color_palette.accent or accent_color
            bg_color = dna.color_palette.background or bg_color

        topic = brief.topic
        prompt_text = brief.prompt or ""
        obj = (brief.objective or "educational").lower()
        audience = brief.target_audience or "teams and creators"
        cta_text = brief.call_to_action or "Learn more"

        domain = self._detect_domain(topic, prompt_text)
        explicit_feats = list(getattr(brief, "explicit_features", []) or [])
        extracted_feats = self._extract_prompt_features(prompt_text)
        all_features = explicit_feats + [f for f in extracted_feats if f not in explicit_feats]
        feature_note = f" with {all_features[0]}" if all_features else ""
        feature_note_2 = f" Built with {all_features[1]}." if len(all_features) > 1 else ""

        # Compose domain-specific, brief-aware narrative beats
        domain_narratives = {
            "billing_fintech_saas": {
                "hook": (f"For {audience}, tracking irregular payments and managing invoices manually steals hours that belong in product development.", "REVENUE WORKFLOW", f"Managing {topic}"),
                "problem": ("Disconnected billing workflows and manual spreadsheet tracking make it easy for receivables to slip through the cracks.", "WORKFLOW FRICTION", "Invoicing Friction"),
                "mechanism": (f"{topic} organizes the billing lifecycle{feature_note}, consolidating invoice tracking and payment requests into a unified workspace.", "CORE ENGINE", "Centralized Invoicing Pipeline"),
                "proof": ("Centralizing your invoicing workflow helps reduce manual reconciliation friction and clarify receivables status.", "CLEAR STATUS", "Operational Predictability"),
                "cta": (f"{cta_text}. Organize your billing workflow today.", "GET STARTED", "Start Today")
            },
            "database_storage_systems": {
                "hook": (f"When database workloads expand, central database storage nodes can experience severe connection saturation for {audience}.", "SYSTEM CAPACITY", f"Scaling {topic}"),
                "problem": ("Single-node database architectures struggle when concurrent read and write operations compete for fixed connection pools.", "CONCURRENCY CEILING", "Connection Pool Saturation"),
                "mechanism": (f"{topic} partitions data across independent storage nodes{feature_note}, distributing read and write operations across the cluster.", "DATA ARCHITECTURE", "Horizontal Partitioning"),
                "proof": ("Horizontal data distribution isolates query hotspots and helps distributed clusters handle expanding data volumes.", "SYSTEM BALANCE", "Balanced Workload"),
                "cta": (f"{cta_text}. Explore horizontal data architecture patterns today.", "SYSTEM GUIDE", "Architecture Guide")
            },
            "hardware_electronics_physical": {
                "hook": (f"For {audience}, sustained typing on flat keyboards forces unnatural wrist pronation, leading to forearm strain during daily work.", "WORKPLACE ERGONOMICS", f"The Design of {topic}"),
                "problem": ("Fixed, unnatural physical angles force repetitive tendon stress during long daily work sessions.", "PHYSICAL STRAIN", "Repetitive Strain Friction"),
                "mechanism": (f"{topic} is built around supportive physical ergonomics{feature_note}, encouraging neutral joint alignment during extended use.", "ERGONOMIC DESIGN", "Neutral Geometry"),
                "proof": ("Working in a neutral posture helps minimize physical fatigue and supports comfortable, sustained daily focus.", "DAILY COMFORT", "Sustained Typing Ease"),
                "cta": (f"{cta_text}. Upgrade your daily workspace setup with {topic} today.", "UPGRADE SETUP", "Order Setup")
            },
            "finance_investing_trading": {
                "hook": (f"Over time, shifting market prices distort portfolio balances, exposing asset allocations to uncalculated drift for {audience}.", "PORTFOLIO DRIFT", f"Managing {topic}"),
                "problem": ("Without consistent oversight, emotional market timing and manual trades often drift portfolios away from strategic targets.", "EMOTIONAL DRAG", "The Cost of Manual Timing"),
                "mechanism": (f"{topic} provides structured portfolio analysis tools{feature_note}, tracking asset allocation against defined risk parameters.", "DISCIPLINED ENGINE", "Rules-Based Allocation"),
                "proof": ("Adopting a disciplined rules-based framework helps maintain consistency across market cycles without emotional guesswork.", "PORTFOLIO DISCIPLINE", "Disciplined Oversight"),
                "cta": (f"{cta_text}. Review structured portfolio allocation frameworks today.", "PORTFOLIO REVIEW", "Review Strategy")
            },
            "devops_infrastructure_cloud": {
                "hook": (f"For engineering teams, deploying complex distributed services through ad-hoc procedures introduces configuration drift for {audience}.", "RELEASE FRICTION", f"Modernizing {topic}"),
                "problem": ("Unstandardized deployment steps make releases stressful and leave teams troubleshooting preventable environment inconsistencies.", "PIPELINE FRICTION", "Environment Drift"),
                "mechanism": (f"{topic} structures deployment workflows{feature_note}, coordinating release sequences into a consistent automated pipeline.", "DEPLOYMENT ENGINE", "Automated Release Pipeline"),
                "proof": ("Standardizing routine release sequences reduces deployment friction and helps engineering teams ship updates with greater consistency.", "RELEASE CONSISTENCY", "Repeatable Releases"),
                "cta": (f"{cta_text}. Standardize your deployment workflows today.", "DEPLOY TODAY", "Automate Releases")
            },
            "security_auth_privacy": {
                "hook": (f"For {audience}, static perimeter defenses leave internal security boundaries vulnerable once credentials are inadvertently exposed.", "PERIMETER RISK", f"The Security of {topic}"),
                "problem": ("Broad, unsegmented permissions turn single compromised credentials into wide lateral security exposures.", "ACCESS EXPOSURE", "Excessive Permissions"),
                "mechanism": (f"{topic} establishes structured access controls{feature_note}, enforcing explicit verification boundaries across services.", "ACCESS ENGINE", "Verification Boundaries"),
                "proof": ("Enforcing fine-grained access policies helps restrict unauthorized lateral movement and provides clear audit visibility.", "AUDIT VISIBILITY", "Verified Access Boundaries"),
                "cta": (f"{cta_text}. Strengthen your identity and access controls today.", "SECURE PLATFORM", "Strengthen Security")
            },
            "ai_ml_automation": {
                "hook": (f"For {audience}, operationalizing modern machine learning workflows often stalls when models lack structured deployment frameworks.", "WORKFLOW BOTTLENECK", f"Deploying {topic}"),
                "problem": ("Fragmented experiment scripts and unversioned prompts make machine learning results difficult to reproduce and monitor in production.", "REPRODUCIBILITY GAP", "Unversioned Iteration"),
                "mechanism": (f"{topic} provides workflow tooling{feature_note}, coordinating evaluation routines and production pipeline execution.", "WORKFLOW ENGINE", "Structured Pipeline"),
                "proof": ("Coordinating inference pipelines in a structured workflow enables teams to iterate with clearer operational visibility.", "PIPELINE CLARITY", "Operational Clarity"),
                "cta": (f"{cta_text}. Explore machine learning workflow tools today.", "EXPLORE AI", "Learn More")
            },
            "design_creative_media": {
                "hook": (f"For {audience}, producing high-impact visual creative consistently across multiple formats strains production bandwidth.", "CREATIVE BANDWIDTH", f"Producing {topic}"),
                "problem": ("Repetitive manual resizing and disjointed asset revisions slow down creative teams and dilute brand consistency.", "PRODUCTION DRAG", "Manual Asset Friction"),
                "mechanism": (f"{topic} provides design automation tools{feature_note}, coordinating visual systems into unified production templates.", "DESIGN ENGINE", "Systematic Design Pipeline"),
                "proof": ("Automating layout variations frees creative teams to focus on core visual storytelling and brand direction.", "CREATIVE CLARITY", "Focus on Storytelling"),
                "cta": (f"{cta_text}. Elevate your creative production workflow today.", "ELEVATE DESIGN", "Start Creating")
            },
            "health_wellness_fitness": {
                "hook": (f"For {audience}, balancing demanding daily schedules often leads to inconsistent habits and gradual physical fatigue.", "WELLNESS FRICTION", f"Prioritizing {topic}"),
                "problem": ("Without realistic, structured routines, well-intentioned wellness goals often get derailed by busy daily routines.", "CONSISTENCY GAP", "Routine Fragmentation"),
                "mechanism": (f"{topic} provides structured wellness routines{feature_note}, organizing daily physical habits into manageable steps.", "WELLNESS ENGINE", "Sustainable Habits"),
                "proof": ("Building simple, repeatable daily habits supports sustainable physical energy without overwhelming daily schedules.", "BALANCED ENERGY", "Sustainable Vitality"),
                "cta": (f"{cta_text}. Start your structured wellness routine today.", "START ROUTINE", "Begin Today")
            },
            "general_technology": {
                "hook": (f"For {audience}, navigating the complexities of {topic} requires separating fundamental principles from surface-level misconceptions.", "CORE PROBLEM", f"Understanding {topic}"),
                "problem": ("Traditional approaches rely on fragmented tools that increase operational friction and slow down execution.", "SYSTEM FRICTION", "Operational Friction"),
                "mechanism": (f"{topic} establishes a unified framework{feature_note}, coordinating critical workflows into a cohesive pipeline.", "CORE ARCHITECTURE", "Structured Execution Engine"),
                "proof": ("Applying a consistent, structured approach reduces workflow friction and provides dependable operational clarity.", "MEASURED RESULTS", "Verified Workflow Clarity"),
                "cta": (f"{cta_text}. Take the next step with {topic} today.", "NEXT STEPS", "Explore Now")
            }
        }
        narrative_source = domain_narratives.get(domain, domain_narratives["general_technology"])

        # Determine beat roles according to scene count
        if scene_count == 3:
            beat_roles = [
                ("hook", narrative_source["hook"][1], narrative_source["hook"][2], narrative_source["hook"][0]),
                ("core_mechanism", narrative_source["mechanism"][1], narrative_source["mechanism"][2], narrative_source["mechanism"][0]),
                ("call_to_action", narrative_source["cta"][1], narrative_source["cta"][2], narrative_source["cta"][0])
            ]
        elif scene_count == 4:
            beat_roles = [
                ("hook", narrative_source["hook"][1], narrative_source["hook"][2], narrative_source["hook"][0]),
                ("problem_statement", narrative_source["problem"][1], narrative_source["problem"][2], narrative_source["problem"][0]),
                ("core_mechanism", narrative_source["mechanism"][1], narrative_source["mechanism"][2], narrative_source["mechanism"][0]),
                ("call_to_action", narrative_source["cta"][1], narrative_source["cta"][2], narrative_source["cta"][0])
            ]
        else:
            beat_roles = [
                ("hook", narrative_source["hook"][1], narrative_source["hook"][2], narrative_source["hook"][0]),
                ("problem_statement", narrative_source["problem"][1], narrative_source["problem"][2], narrative_source["problem"][0]),
                ("core_mechanism", narrative_source["mechanism"][1], narrative_source["mechanism"][2], narrative_source["mechanism"][0]),
                ("proof_point", narrative_source["proof"][1], narrative_source["proof"][2], narrative_source["proof"][0]),
                ("call_to_action", narrative_source["cta"][1], narrative_source["cta"][2], narrative_source["cta"][0])
            ]
            while len(beat_roles) < scene_count:
                idx = len(beat_roles)
                beat_roles.insert(-1, ("detail_step", f"PHASE {idx}", f"Operational Detail {idx}", f"Step {idx} refines the system parameters to ensure continuous operational consistency across workflows."))

        # Generate Script & Storyboard with distinct metaphors and timing calibration
        storyboard_scenes: List[SceneSchema] = []
        script_beats: List[ScriptBeat] = []
        full_narration_parts: List[str] = []
        used_metaphor_objects: List[str] = []
        current_time = 0.0

        for i in range(scene_count):
            dur = durations[i]
            role, badge, title_template, base_narration = beat_roles[i]

            # Timing calibration: adjust words to match target pacing WPM comfortably
            target_word_count = max(8, int(dur * words_per_second))
            words = base_narration.split()

            if len(words) < target_word_count - 5:
                # Add domain-relevant elaboration without generic filler
                if role == "hook":
                    base_narration += f" Understanding this friction is the first step for {audience}."
                elif role == "problem_statement":
                    base_narration += " Addressing this root cause prevents compound failures down the line."
                elif role == "core_mechanism" and feature_note_2:
                    base_narration += f"{feature_note_2}"
                elif role == "proof_point":
                    base_narration += " Teams adopting this workflow maintain reliable progress."

            full_narration_parts.append(base_narration)
            script_beats.append(ScriptBeat(
                beat_id=f"beat_{i+1:02d}",
                title=title_template,
                narration=base_narration,
                estimated_seconds=dur
            ))

            # Select concrete visual metaphor avoiding repetition
            metaphor_detail = MetaphorEngine.select_metaphor(
                text=base_narration,
                topic=topic,
                narrative_beat=role,
                previously_used_objects=used_metaphor_objects
            )
            used_metaphor_objects.append(metaphor_detail.visual_object)
            legacy_metaphor = MetaphorEngine.get_legacy_metaphor_keyword(metaphor_detail)

            # Scene 3D / Metaphor Object matching SceneObject schema
            scene_objects = [
                SceneObject(
                    object_id=f"obj_metaphor_{i+1:02d}",
                    type="metaphor",
                    metaphor=legacy_metaphor,
                    position_x=0.5,
                    position_y=0.5,
                    scale=1.0,
                    opacity=1.0,
                    color_hex=primary_color if i % 2 == 0 else accent_color,
                    properties={
                        "detailed_object": metaphor_detail.visual_object,
                        "concept": metaphor_detail.concept,
                        "rationale": metaphor_detail.rationale,
                        "animation_note": metaphor_detail.suggested_animation
                    }
                )
            ]

            # Typography Overlays matching SceneTypography schema
            typography = [
                SceneTypography(
                    text=title_template,
                    role="title",
                    position_x=0.5,
                    position_y=0.20,
                    font_size=28 if i == 0 else 24,
                    color_hex="#FFFFFF",
                    anchor="center",
                    start_time=0.0,
                    end_time=dur
                ),
                SceneTypography(
                    text=badge,
                    role="subtitle",
                    position_x=0.5,
                    position_y=0.12,
                    font_size=16,
                    color_hex=primary_color,
                    anchor="center",
                    start_time=0.0,
                    end_time=dur
                )
            ]

            # Scene Audio Cues matching SceneAudioCue schema
            audio_cues = [
                SceneAudioCue(
                    cue_id=f"cue_{i+1}_entry",
                    type="sfx",
                    timestamp_offset=0.1,
                    sound_name="whoosh_snap" if i == 0 else "blip",
                    volume=0.4
                )
            ]

            # Construct structured claim provenance for this scene
            scene_claims = [
                ClaimMetadata(
                    claim_text=f"Visual metaphor: {metaphor_detail.visual_object} represents {metaphor_detail.concept}",
                    claim_category="creative_metaphor",
                    source_type="creative_interpretation",
                    supporting_reference="creative_license:metaphor",
                    verification_status="creative_license",
                    confidence=1.0
                )
            ]
            if role == "hook" or role == "problem_statement":
                scene_claims.append(ClaimMetadata(
                    claim_text=base_narration,
                    claim_category="hypothetical_example",
                    source_type="hypothetical_example",
                    supporting_reference="creative_license:narrative_context",
                    verification_status="creative_license",
                    confidence=0.95
                ))
            elif role == "core_mechanism":
                if all_features:
                    scene_claims.append(ClaimMetadata(
                        claim_text=base_narration,
                        claim_category="product_feature",
                        source_type="user_brief_explicit",
                        supporting_reference="brief.explicit_features" if explicit_feats else "brief.prompt",
                        verification_status="user_supplied",
                        confidence=1.0
                    ))
                else:
                    scene_claims.append(ClaimMetadata(
                        claim_text=base_narration,
                        claim_category="conceptual_explanation",
                        source_type="user_brief_inferred",
                        supporting_reference="brief.topic",
                        verification_status="user_supplied",
                        confidence=0.90
                    ))
            elif role == "proof_point":
                scene_claims.append(ClaimMetadata(
                    claim_text=base_narration,
                    claim_category="conceptual_explanation",
                    source_type="user_brief_inferred",
                    supporting_reference="brief.topic",
                    verification_status="user_supplied",
                    confidence=0.90
                ))
            elif role == "call_to_action":
                scene_claims.append(ClaimMetadata(
                    claim_text=base_narration,
                    claim_category="general_statement",
                    source_type="user_brief_explicit",
                    supporting_reference="brief.call_to_action",
                    verification_status="user_supplied",
                    confidence=1.0
                ))

            scene_schema = SceneSchema(
                scene_id=f"sc_{i+1:02d}",
                index=i,
                duration=dur,
                start_time=round(current_time, 2),
                end_time=round(current_time + dur, 2),
                purpose=f"Deliver narrative beat '{role}' for '{brief.topic}'",
                narrative_beat=role,
                badge=badge,
                title=title_template,
                narration=base_narration,
                keyphrase=badge.split()[-1] if len(badge.split()) > 0 else "CORE",
                metaphor=legacy_metaphor,
                metaphor_detail=metaphor_detail,
                background=SceneBackground(
                    type="solid",
                    color_hex=bg_color,
                    grid_overlay=True
                ),
                objects=scene_objects,
                typography=typography,
                camera=SceneCamera(
                    zoom=1.05 if role == "hook" else 1.0,
                    pan_x=0.0,
                    pan_y=0.0,
                    tilt=0.0
                ),
                lighting=SceneLighting(
                    style="dark_studio",
                    ambient_color="#101822",
                    intensity=0.85,
                    key_light=primary_color
                ),
                animation=SceneAnimation(
                    entry_type="spring_in" if role == "hook" else "fade_slide_up",
                    exit_type="fade_out",
                    loop_type="pulse",
                    duration=0.4
                ),
                transitions=SceneTransition(
                    transition_in="cut" if i == 0 else "wipe",
                    transition_out="cut",
                    duration=0.2
                ),
                audio_cues=audio_cues,
                style_instructions=direction.motion_language,
                claims=scene_claims
            )

            storyboard_scenes.append(scene_schema)
            current_time += dur

        # Assemble Full Plan
        plan_id = f"plan_{uuid.uuid4().hex[:10]}"
        proj_id = project_id or f"proj_{uuid.uuid4().hex[:8]}"

        width, height = 720, 1280
        if brief.aspect_ratio == brief.aspect_ratio.ratio_16_9:
            width, height = 1280, 720
        elif brief.aspect_ratio == brief.aspect_ratio.ratio_1_1:
            width, height = 1080, 1080
        elif brief.aspect_ratio == brief.aspect_ratio.ratio_4_5:
            width, height = 1080, 1350

        production_script = ProductionScript(
            title=f"{brief.topic} Narrative Plan",
            hook=storyboard_scenes[0].narration,
            beats=script_beats,
            cta=brief.call_to_action or "Learn more",
            full_narration=" ".join(full_narration_parts)
        )

        plan_claims = [c for sc in storyboard_scenes for c in sc.claims]

        plan = ProductionPlanSchema(
            plan_id=plan_id,
            project_id=proj_id,
            claims=plan_claims,
            project_settings=ProjectSettingsSummary(
                aspect_ratio=brief.aspect_ratio.value,
                resolution="720p",
                width=width,
                height=height,
                fps=30
            ),
            creative_direction=CreativeDirectionSummary(
                topic=brief.topic,
                target_audience=brief.target_audience,
                tone=brief.tone,
                hook_strategy=direction.hook_strategy,
                visual_style=direction.main_visual_approach,
                direction_id=direction.direction_id,
                title=direction.title,
                concept=direction.concept,
                why_it_fits=direction.why_it_fits
            ),
            script=production_script,
            storyboard=storyboard_scenes,
            scene_sequence=[sc.scene_id for sc in storyboard_scenes],
            asset_references=brief.asset_references,
            audio_instructions=AudioInstructions(
                voice_id="en-US-ChristopherNeural",
                voice_provider="edge",
                bgm_track="procedural_synth_pulse",
                bgm_volume=0.18,
                sfx_enabled=True,
                ducking_db=-14.0
            ),
            rendering_settings=RenderingSettings(
                engine_type="legacy_pillow_ffmpeg",
                pillow_render_quality="high",
                preview_resolution="720p"
            ),
            creative_brief=brief,
            selected_direction=direction,
            creation_mode=brief.creation_mode.value,
            provenance={
                "provider": "deterministic_local_engine",
                "actual_provider_used": "deterministic_creative_provider",
                "is_deterministic": True,
                "external_model_called": False,
                "fallback_occurred": False,
                "creation_mode": brief.creation_mode.value,
                "notes": "Generated deterministically using brief-aware narrative taxonomy without external model calls or API subscriptions."
            }
        )

        # Validate structure and evaluate quality with objective rubric
        CreativePlanValidator.validate_plan_structure(plan, target_duration=target_duration)

        quality_report = CreativePlanValidator.evaluate_quality(plan, brief=brief)
        plan.quality_report = quality_report

        return plan

    async def regenerate_scene(
        self,
        scene_id: str,
        plan: ProductionPlanSchema,
        request: SceneRegenerateRequest,
        brief: Optional[CreativeBrief] = None
    ) -> SceneSchema:
        """
        Regenerates an individual scene in-place while keeping timing and neighboring scenes intact.
        """
        target_scene: Optional[SceneSchema] = None
        target_idx = -1
        for idx, sc in enumerate(plan.storyboard):
            if sc.scene_id == scene_id:
                target_scene = sc
                target_idx = idx
                break

        if not target_scene:
            raise ValueError(f"Scene with ID '{scene_id}' not found in production plan.")

        # Apply overrides
        topic = plan.creative_direction.topic
        narration = request.narration_override or target_scene.narration
        title = request.title_override or target_scene.title
        instructions = request.instructions or ""

        if instructions and not request.narration_override:
            narration = f"{narration.rstrip('.')} addressing: {instructions}."

        existing_objects = []
        for sc in plan.storyboard:
            if sc.scene_id != scene_id:
                meta = getattr(sc, "metaphor_detail", None)
                if isinstance(meta, dict):
                    existing_objects.append(meta.get("visual_object"))
                elif hasattr(meta, "visual_object"):
                    existing_objects.append(meta.visual_object)
                else:
                    existing_objects.append(getattr(sc, "metaphor", ""))

        if request.metaphor_override:
            metaphor_detail = VisualMetaphorDetail(
                concept="Manual Override",
                visual_object=request.metaphor_override,
                rationale=f"Direct user requested visual object: {request.metaphor_override}",
                suggested_animation="Dynamic 3D reveal with spring entrance and illumination pulse.",
                confidence=1.0,
                renderer_notes="Directly specified by user instruction"
            )
            legacy_meta = MetaphorEngine.get_legacy_metaphor_keyword(metaphor_detail)
        else:
            metaphor_detail = MetaphorEngine.select_metaphor(
                text=f"{instructions} {narration}",
                topic=topic,
                narrative_beat=target_scene.narrative_beat,
                previously_used_objects=existing_objects
            )
            legacy_meta = MetaphorEngine.get_legacy_metaphor_keyword(metaphor_detail)

        # Update scene
        target_scene.title = title
        target_scene.narration = narration
        target_scene.metaphor = legacy_meta
        target_scene.metaphor_detail = metaphor_detail
        if target_scene.objects:
            target_scene.objects[0].metaphor = legacy_meta
            target_scene.objects[0].properties["detailed_object"] = metaphor_detail.visual_object
            target_scene.objects[0].properties["animation_note"] = metaphor_detail.suggested_animation

        for typo in target_scene.typography:
            if typo.role == "title":
                typo.text = title

        # Re-evaluate quality of overall plan
        quality = CreativePlanValidator.evaluate_quality(plan, brief=brief)
        plan.quality_report = quality

        return target_scene
