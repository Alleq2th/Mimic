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
from ...planning.claims import ClaimAuditor
from ..prompt_interpreter import PromptInterpreter, is_instruction_like_topic, _INSTRUCTION_START
from ..story_engine import StoryEngine, should_use_story_engine
from ..themes import detect_theme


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
        # Pick the domain with the most distinct keyword hits (ties keep the order
        # above) so one incidental word, e.g. "infrastructure" in a security brief,
        # cannot override the actual subject.
        best_domain, best_hits = "general_technology", 0
        for domain, kws in domain_keywords.items():
            hits = sum(1 for kw in kws if re.search(r'\b' + re.escape(kw) + r'\b', combined))
            if hits > best_hits:
                best_domain, best_hits = domain, hits
        return best_domain

    @staticmethod
    def _extract_prompt_features(prompt: Optional[str]) -> List[str]:
        if not prompt:
            return []
        parts = [p.strip() for p in re.split(r'[,;.]', prompt) if p.strip()]
        return [p for p in parts if len(p) > 5]

    @staticmethod
    def _humanize(text: str) -> str:
        return re.sub(r"[_]+", " ", text or "").strip()

    @staticmethod
    def _feature_phrase(feature: str) -> str:
        f = feature.strip().rstrip(".")
        if f[:1].isupper() and not f[:2].isupper():
            f = f[0].lower() + f[1:]
        return f

    _DESCRIPTION_NOUNS = (r"\b(app|application|tool|platform|product|device|service|software|hardware|keyboard|"
                          r"camera|engine|suite|solution|brand|network|api|sdk|algorithm|marketplace|plugin|extension|"
                          r"gear|wearable|monitor|bot|assistant|studio|agency|course|community)s?\b")

    @classmethod
    def _product_description(cls, prompt: Optional[str]) -> Optional[str]:
        """First prompt sentence when it describes the subject itself (user-supplied)."""
        if not prompt:
            return None
        first = re.split(r"(?<=[.!?])\s+", prompt.strip())[0].strip().rstrip(".!?").strip()
        if not first or len(first.split()) > 18:
            return None
        if re.match(r"^(explaining|explain|why|how|what|a\s+manifesto|an?\s+(guide|overview|tutorial|explainer))\b", first, re.IGNORECASE):
            return None
        if _INSTRUCTION_START.match(first) or re.search(r"\b(video|film|reel|clip|commercial|trailer)\b", first, re.IGNORECASE):
            return None  # an instruction to the tool, not a description of the subject
        if re.search(cls._DESCRIPTION_NOUNS, first, re.IGNORECASE):
            return first
        return None

    @staticmethod
    def _domain_narrative(domain: str, topic: str, audience: str, is_product: bool) -> Dict[str, tuple]:
        """Each entry: (narration, badge, title). No entry asserts a product capability."""
        hook_title = f"Why {topic}" if is_product else f"Understanding {topic}"
        n = {
            "billing_fintech_saas": {
                "hook": (f"For {audience}, tracking who has paid and who still owes quietly eats into real work.", "MONEY ON THE MIND", hook_title),
                "problem": ("Payment details scattered across messages and spreadsheets make it easy to lose track of what is outstanding.", "LOST IN THE THREAD", "Scattered Payment Details"),
                "concept": ("Every payment moves through clear states: requested, pending, settled. Seeing them clearly keeps cash flow predictable.", "PAYMENT STATES", "How Payments Flow"),
                "proof": ("When payment status is easy to see, following up and planning ahead get easier.", "CLEAR STATUS", "Clarity You Can Plan Around"),
            },
            "database_storage_systems": {
                "hook": (f"As workloads grow, a single database node runs short of capacity, and {audience} feel it first.", "SYSTEM CAPACITY", f"Scaling {topic}" if not is_product else hook_title),
                "problem": ("When reads and writes compete for one fixed connection pool, latency climbs and queues form.", "CONCURRENCY CEILING", "Connection Pool Saturation"),
                "concept": ("Horizontal partitioning splits data across independent nodes, so load spreads out instead of piling up.", "DATA ARCHITECTURE", "Horizontal Partitioning"),
                "proof": ("Spreading data this way isolates hotspots and gives a growing system room to expand.", "SYSTEM BALANCE", "Balanced Workload"),
            },
            "finance_investing_trading": {
                "hook": ("Over time, shifting market prices can quietly pull a portfolio away from its intended balance.", "PORTFOLIO DRIFT", f"Managing {topic}" if not is_product else hook_title),
                "problem": ("Without consistent oversight, reactive trades and emotional timing drift portfolios away from their targets.", "EMOTIONAL DRAG", "The Cost of Reactive Timing"),
                "concept": ("A rules-based approach sets allocations and risk limits in advance, then measures against them, not headlines.", "DISCIPLINED APPROACH", "Rules-Based Allocation"),
                "proof": ("Discipline means applying the same rules in every market. It does not remove market risk.", "PORTFOLIO DISCIPLINE", "Disciplined Oversight"),
            },
            "devops_infrastructure_cloud": {
                "hook": (f"For {audience}, shipping services through ad-hoc manual steps invites configuration drift.", "RELEASE FRICTION", hook_title),
                "problem": ("When every release follows different steps, environments drift apart and preventable issues reach production.", "PIPELINE FRICTION", "Environment Drift"),
                "concept": ("The core idea is repeatability: define release steps once, then run them identically everywhere.", "REPEATABILITY", "Repeatable Releases"),
                "proof": ("Repeatable releases make deployments calmer and easier to troubleshoot when something goes wrong.", "RELEASE CONSISTENCY", "Calmer Deployments"),
            },
            "security_auth_privacy": {
                "hook": (f"For {audience}, a perimeter-only defense leaves internal systems exposed once one credential leaks.", "PERIMETER RISK", hook_title),
                "problem": ("Broad, unsegmented permissions can turn one compromised account into a much wider exposure.", "ACCESS EXPOSURE", "Excessive Permissions"),
                "concept": ("The principle is least privilege: every request is checked, and every identity gets only what it needs.", "LEAST PRIVILEGE", "Verify Every Request"),
                "proof": ("Narrow, explicit access rules limit how far one mistake can spread.", "CONTAINED RISK", "Smaller Blast Radius"),
            },
            "ai_ml_automation": {
                "hook": (f"For {audience}, machine learning work often stalls between a promising experiment and dependable production.", "WORKFLOW BOTTLENECK", hook_title),
                "problem": ("Scattered scripts and unversioned prompts make results hard to reproduce and harder to monitor.", "REPRODUCIBILITY GAP", "Unversioned Iteration"),
                "concept": ("The core idea is structure: versioned inputs, repeatable evaluations, and a clear path to production.", "STRUCTURE", "From Experiment to Production"),
                "proof": ("With clear structure, teams can see what changed, why results moved, and what to try next.", "CLARITY", "See What Changed"),
            },
            "design_creative_media": {
                "hook": (f"For {audience}, producing strong visuals consistently across every format stretches production time thin.", "CREATIVE BANDWIDTH", hook_title),
                "problem": ("Repetitive resizing and scattered revisions slow creative work and wear away brand consistency.", "PRODUCTION DRAG", "Repetitive Production"),
                "concept": ("Systematic design defines type, colour and layout once, so every new format starts consistent.", "DESIGN SYSTEMS", "Define It Once"),
                "proof": ("With a consistent system, more time goes to the story and less to repetitive production.", "CREATIVE FOCUS", "Focus on Storytelling"),
            },
            "health_wellness_fitness": {
                "hook": (f"For {audience}, demanding schedules can make healthy routines hard to keep consistent.", "WELLNESS FRICTION", hook_title),
                "problem": ("Ambitious plans that ignore real schedules tend to break down within a few busy weeks.", "CONSISTENCY GAP", "Plans That Break"),
                "concept": ("Sustainable routines start small: a few realistic steps that fit the day you actually have.", "START SMALL", "Sustainable Habits"),
                "proof": ("Small, repeatable habits are easier to keep, and consistency lets them add up.", "STEADY PROGRESS", "Habits That Add Up"),
            },
            "general_technology": {
                "hook": (f"For {audience}, understanding {topic} starts with separating core principles from surface-level noise.", "CORE QUESTION", hook_title),
                "problem": ("Fragmented tools and unclear processes add friction and slow down the work that matters.", "FRICTION", "Where Work Slows Down"),
                "concept": (f"At its core, {topic} comes down to a few principles that make the details easier to reason about.", "FIRST PRINCIPLES", "The Core Idea"),
                "proof": ("A clear mental model makes good decisions easier to make, explain, and adjust.", "CLEAR THINKING", "A Clearer Mental Model"),
            },
        }
        if domain == "hardware_electronics_physical":
            if "keyboard" in topic.lower() or "typing" in topic.lower():
                return {
                    "hook": (f"For {audience}, long hours on a flat keyboard can push wrists into awkward angles.", "WORKSPACE ERGONOMICS", hook_title),
                    "problem": ("Fixed, flat layouts leave little room to adjust posture across a long working session.", "FIXED ANGLES", "Fixed-Angle Friction"),
                    "concept": ("Ergonomic design starts from the body, keeping wrists and shoulders closer to neutral.", "ERGONOMIC DESIGN", "Designed Around the Body"),
                    "proof": ("A more neutral posture can make long working sessions feel more comfortable.", "DAILY COMFORT", "Comfort Over Long Sessions"),
                }
            return {
                "hook": (f"For {audience}, the hardware you use every day shapes how comfortably you stay focused.", "EVERYDAY HARDWARE", hook_title),
                "problem": ("Gear that ignores how people actually work adds small frustrations across a long day.", "SMALL FRUSTRATIONS", "Gear That Gets in the Way"),
                "concept": ("Good hardware design starts with how people actually hold, see and use a device.", "HUMAN-CENTRED DESIGN", "Built Around People"),
                "proof": ("When a tool fits the way you work, it fades into the background.", "FITS THE WORK", "Out of the Way"),
            }
        return n.get(domain, n["general_technology"])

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
                hook_strategy="Contrasting emotional human timing with systematic, rules-based rebalancing.",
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
                hook_strategy="Direct bold assertion exposing a common implementation mistake.",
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
        # Creative prompts: interpret the prompt (subject vs. script vs. visual/audio directions)
        # and build a scene-matched story. Factual product/explainer briefs keep the domain engine below.
        interp = PromptInterpreter.interpret(brief.topic, brief.prompt)
        theme_name = detect_theme(interp.subject, interp.title or "", brief.topic if not is_instruction_like_topic(brief.topic, brief.prompt) else "", brief.prompt or "")
        if should_use_story_engine(brief, interp, theme_name, self._detect_domain(brief.topic, brief.prompt)):
            return StoryEngine.build(brief, direction, interp, theme_name, project_id=project_id)
        if is_instruction_like_topic(brief.topic, brief.prompt) and interp.subject:
            # The UI sends the first 100 prompt characters as the topic; use the parsed subject instead.
            brief = brief.model_copy(update={"topic": re.sub(r"^(?:our|my|your|the|a|an)\s+", "", interp.subject, flags=re.IGNORECASE)})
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
        cta_text = brief.call_to_action or "Learn more"

        domain = self._detect_domain(topic, prompt_text)
        raw_audience = brief.target_audience or "teams and creators"
        audience = "tech teams" if raw_audience == "general_tech" else self._humanize(raw_audience)
        explicit_feats = [f.strip() for f in (getattr(brief, "explicit_features", []) or []) if f and f.strip()]
        description = self._product_description(prompt_text)
        is_product = bool(description or explicit_feats) or any(
            w in obj for w in ["commercial", "product", "conversion", "launch", "lead", "sales", "advert"]
        )

        # Neutral, persuasive narration about the subject area. These lines never
        # state that the named product performs any capability; product facts come
        # only from the brief (description, explicit features, verified claims).
        narrative_source = self._domain_narrative(domain, topic, audience, is_product)

        # ---- Mechanism: only what the brief supplies about the subject ----
        mechanism_segments: List[tuple] = []
        if description:
            desc = description
            if re.match(r"^(A|An|The)\b", desc):
                desc = desc[0].lower() + desc[1:]
            if re.match(r"^(a|an|the)\b", desc, re.IGNORECASE):
                mechanism_segments.append((f"{topic} is {desc}.", "prompt_description"))
            else:
                mechanism_segments.append((f"{topic}: {desc}.", "prompt_description"))
        if explicit_feats:
            lead = "It comes with" if mechanism_segments else f"{topic} comes with"
            mechanism_segments.append((f"{lead} {self._feature_phrase(explicit_feats[0])}.", "explicit_feature"))
            if len(explicit_feats) > 1:
                mechanism_segments.append((f"It also offers {self._feature_phrase(explicit_feats[1])}.", "explicit_feature"))
        for vc in (getattr(brief, "verified_claims", []) or [])[:1]:
            if vc and vc.strip():
                mechanism_segments.append((vc.strip().rstrip(".") + ".", "verified_claim"))
        if not is_product:
            concept_text, mech_badge, mech_title = narrative_source["concept"]
            if not description and topic.lower() not in concept_text.lower():
                concept_text = f"In {topic}, {concept_text[0].lower()}{concept_text[1:]}"
            mechanism_segments.append((concept_text, "generated_concept"))
        else:
            if not mechanism_segments:
                mechanism_segments.append((f"That is where {topic} comes in, made with {audience} in mind.", "generated_positioning"))
            mech_badge, mech_title = "INTRODUCING", f"Meet {topic}"

        cta_tail = ""
        if topic.lower() not in cta_text.lower():
            cta_tail = f"Discover {topic}." if is_product else f"Keep exploring {topic}."
        cta_segments = [(cta_text.rstrip(".!") + ".", "cta")]
        if cta_tail:
            cta_segments.append((cta_tail, "generated_cta"))

        hook = narrative_source["hook"]
        problem = narrative_source["problem"]
        proof = narrative_source["proof"]
        beats = {
            "hook": ("hook", hook[1], hook[2], [(hook[0], "generated_context")]),
            "problem": ("problem_statement", problem[1], problem[2], [(problem[0], "generated_context")]),
            "mechanism": ("core_mechanism", mech_badge, mech_title, mechanism_segments),
            "proof": ("proof_point", proof[1], proof[2], [(proof[0], "generated_context")]),
            "cta": ("call_to_action", "NEXT STEP", "Take the Next Step", cta_segments),
        }
        if scene_count == 3:
            beat_roles = [beats["hook"], beats["mechanism"], beats["cta"]]
        elif scene_count == 4:
            beat_roles = [beats["hook"], beats["problem"], beats["mechanism"], beats["cta"]]
        else:
            beat_roles = [beats["hook"], beats["problem"], beats["mechanism"], beats["proof"], beats["cta"]]
            while len(beat_roles) < scene_count:
                idx = len(beat_roles)
                beat_roles.insert(-1, ("detail_step", f"STEP {idx}", f"Step {idx}: Apply It",
                                       [(f"Step {idx}: revisit the basics and apply them one piece at a time.", "generated_context")]))

        fillers = {
            "hook": f"Understanding this friction is the first step for {audience}.",
            "problem_statement": "Naming the root cause is where better decisions begin.",
            "proof_point": "That clarity makes the next decision easier.",
        }

        # Generate Script & Storyboard with distinct metaphors and timing calibration
        storyboard_scenes: List[SceneSchema] = []
        script_beats: List[ScriptBeat] = []
        full_narration_parts: List[str] = []
        used_metaphor_objects: List[str] = []
        current_time = 0.0

        for i in range(scene_count):
            dur = durations[i]
            role, badge, title_template, segments = beat_roles[i]
            segments = list(segments)

            # Timing calibration: pad only with neutral context lines...
            target_word_count = max(8, int(dur * words_per_second))
            if sum(len(t.split()) for t, _ in segments) < target_word_count - 5 and role in fillers:
                segments.append((fillers[role], "generated_context"))
            # ...and trim optional generated lines (never brief evidence) when over budget.
            max_words = max(10, int(dur * 170.0 / 60.0))
            optional = ("generated_context", "generated_concept", "generated_cta")
            while sum(len(t.split()) for t, _ in segments) > max_words and len(segments) > 1:
                drop_idx = next((k for k in range(len(segments) - 1, 0, -1) if segments[k][1] in optional), None)
                if drop_idx is None:
                    break
                segments.pop(drop_idx)

            base_narration = " ".join(t for t, _ in segments)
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

            typography = [
                SceneTypography(
                    text=title_template, role="title", position_x=0.5, position_y=0.20,
                    font_size=28 if i == 0 else 24, color_hex="#FFFFFF", anchor="center",
                    start_time=0.0, end_time=dur
                ),
                SceneTypography(
                    text=badge, role="subtitle", position_x=0.5, position_y=0.12,
                    font_size=16, color_hex=primary_color, anchor="center",
                    start_time=0.0, end_time=dur
                )
            ]

            audio_cues = [
                SceneAudioCue(
                    cue_id=f"cue_{i+1}_entry",
                    type="sfx",
                    timestamp_offset=0.1,
                    sound_name="whoosh_snap" if i == 0 else "blip",
                    volume=0.4
                )
            ]

            # Claim records describe the actual text, sentence by sentence,
            # not the scene's narrative role.
            scene_claims = [ClaimAuditor.metaphor_claim(metaphor_detail.visual_object, metaphor_detail.concept)]
            for seg_text, origin in segments:
                scene_claims.extend(ClaimAuditor.classify_text(
                    seg_text, brief, origin=origin, location="narration", is_cta=(origin == "cta")
                ))
            scene_claims.extend(ClaimAuditor.claims_for_typography(
                [(t.role, t.text) for t in typography], brief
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
                engine_type="motion_canvas",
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

    @staticmethod
    def _interpret_and_apply_scene_instructions(
        target_scene: SceneSchema,
        instructions: str,
        request: SceneRegenerateRequest
    ) -> Dict[str, Any]:
        """
        Deterministically interprets user instructions to update supported scene properties:
        - Camera movement and zoom
        - Background colour and grid
        - Supported visual metaphor
        - Object scale and animation
        - Scene transitions
        - Narration only when explicitly requested
        Preserves existing scene values when an instruction cannot be reliably interpreted.
        """
        inst = (instructions or "").strip()
        changes_applied: Dict[str, Any] = {}

        # 1. Title handling
        if request.title_override:
            target_scene.title = request.title_override.strip()
            for typo in target_scene.typography:
                if typo.role == "title":
                    typo.text = target_scene.title
            changes_applied["title"] = target_scene.title
        elif inst:
            title_m = re.search(
                r'(?:(?:change|set|update)\s+(?:the\s+)?(?:title|heading)\s+(?:to\s*[:]?|:)|^(?:title|heading)\s*:\s*)(.+)',
                inst,
                re.IGNORECASE
            )
            if title_m:
                new_title = title_m.group(1).strip().strip('"\'')
                if new_title:
                    target_scene.title = new_title
                    for typo in target_scene.typography:
                        if typo.role == "title":
                            typo.text = new_title
                    changes_applied["title"] = new_title

        # 2. Narration handling:
        # ONLY update narration if narration_override is given OR if user explicitly requested narration change
        if request.narration_override:
            target_scene.narration = request.narration_override.strip()
            changes_applied["narration"] = target_scene.narration
        elif inst:
            narr_m = re.search(
                r'(?:(?:change|set|update)\s+(?:the\s+)?(?:narration|voiceover|script)\s+(?:to\s*[:]?|:)|^(?:narration|voiceover|script)\s*:\s*|new\s+(?:narration|voiceover)\s*:\s*)(.+)',
                inst,
                re.IGNORECASE
            )
            if narr_m:
                new_narr = narr_m.group(1).strip().strip('"\'')
                if new_narr:
                    target_scene.narration = new_narr
                    changes_applied["narration"] = new_narr

        # 3. Background color and grid
        if inst:
            hex_match = re.search(r'#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b', inst)
            if hex_match and any(k in inst.lower() for k in ["background", "bg", "color"]):
                target_scene.background.color_hex = hex_match.group(0)
                changes_applied["background_color"] = target_scene.background.color_hex
            elif re.search(r'\b(?:darker|dark)\s+background\b', inst, re.IGNORECASE):
                target_scene.background.color_hex = "#05070B"
                changes_applied["background_color"] = target_scene.background.color_hex
            elif re.search(r'\bblack\s+background\b', inst, re.IGNORECASE):
                target_scene.background.color_hex = "#000000"
                changes_applied["background_color"] = target_scene.background.color_hex
            elif re.search(r'\b(?:navy|deep blue)\s+background\b', inst, re.IGNORECASE):
                target_scene.background.color_hex = "#0A1128"
                changes_applied["background_color"] = target_scene.background.color_hex
            elif re.search(r'\b(?:violet|purple)\s+background\b', inst, re.IGNORECASE):
                target_scene.background.color_hex = "#120A2A"
                changes_applied["background_color"] = target_scene.background.color_hex

            # Grid overlay
            if re.search(r'\b(?:remove|disable|turn off|without|no)\s+grid\b', inst, re.IGNORECASE):
                target_scene.background.grid_overlay = False
                changes_applied["grid_overlay"] = False
            elif re.search(r'\b(?:add|enable|turn on|with)\s+grid\b', inst, re.IGNORECASE):
                target_scene.background.grid_overlay = True
                changes_applied["grid_overlay"] = True

        # 4. Camera movement, zoom, and easing
        if inst:
            camera_changed = False
            if re.search(r'\b(?:dramatic\s+camera\s+movement|cinematic\s+camera\s+movement|dramatic\s+camera|dramatic\s+movement)\b', inst, re.IGNORECASE):
                target_scene.camera.zoom = 1.10
                target_scene.camera.end_zoom = 1.35
                target_scene.camera.easing = "power3.out"
                target_scene.camera.parallax_enabled = True
                camera_changed = True
            elif re.search(r'\b(?:cinematic|more cinematic)\b', inst, re.IGNORECASE):
                target_scene.camera.zoom = 1.05
                target_scene.camera.end_zoom = 1.25
                target_scene.camera.easing = "power2.inOut"
                target_scene.camera.parallax_enabled = True
                camera_changed = True

            zoom_num = re.search(r'\bzoom\s*(?:in\s*)?(?:to\s*|=)?\s*([0-9]+(?:\.[0-9]+)?)\b', inst, re.IGNORECASE)
            if zoom_num:
                val = float(zoom_num.group(1))
                if 0.5 <= val <= 3.0:
                    target_scene.camera.end_zoom = val
                    camera_changed = True
            elif re.search(r'\b(?:zoom in|push in|punch in)\b', inst, re.IGNORECASE):
                target_scene.camera.end_zoom = max(1.2, (target_scene.camera.end_zoom or 1.1) + 0.15)
                camera_changed = True
            elif re.search(r'\b(?:zoom out|pull out)\b', inst, re.IGNORECASE):
                target_scene.camera.zoom = 1.25
                target_scene.camera.end_zoom = 1.0
                camera_changed = True

            if re.search(r'\bpan\s+left\b', inst, re.IGNORECASE):
                target_scene.camera.pan_x = 0.0
                target_scene.camera.end_pan_x = -0.20
                camera_changed = True
            elif re.search(r'\bpan\s+right\b', inst, re.IGNORECASE):
                target_scene.camera.pan_x = 0.0
                target_scene.camera.end_pan_x = 0.20
                camera_changed = True
            elif re.search(r'\bpan\s+up\b', inst, re.IGNORECASE):
                target_scene.camera.pan_y = 0.0
                target_scene.camera.end_pan_y = -0.15
                camera_changed = True
            elif re.search(r'\bpan\s+down\b', inst, re.IGNORECASE):
                target_scene.camera.pan_y = 0.0
                target_scene.camera.end_pan_y = 0.15
                camera_changed = True

            if re.search(r'\b(?:smooth easing|power2)\b', inst, re.IGNORECASE):
                target_scene.camera.easing = "power2.inOut"
                camera_changed = True
            elif re.search(r'\b(?:dramatic easing|power3)\b', inst, re.IGNORECASE):
                target_scene.camera.easing = "power3.out"
                camera_changed = True

            if camera_changed:
                changes_applied["camera"] = target_scene.camera.model_dump()

        # 5. Visual Metaphor
        if request.metaphor_override:
            meta_kw = MetaphorEngine.get_legacy_metaphor_keyword(request.metaphor_override)
            metaphor_detail = VisualMetaphorDetail(
                concept="Manual Override",
                visual_object=request.metaphor_override,
                rationale=f"Direct user requested visual object: {request.metaphor_override}",
                suggested_animation="Dynamic 3D reveal with spring entrance and illumination pulse.",
                confidence=1.0,
                renderer_notes="Directly specified by user instruction"
            )
            target_scene.metaphor = meta_kw
            target_scene.metaphor_detail = metaphor_detail
            if target_scene.objects:
                target_scene.objects[0].metaphor = meta_kw
                target_scene.objects[0].properties["detailed_object"] = metaphor_detail.visual_object
                target_scene.objects[0].properties["animation_note"] = metaphor_detail.suggested_animation
            changes_applied["metaphor"] = meta_kw
        elif inst:
            metaphor_matched = None
            if re.search(r'\b(?:rotating\s+3d\s+product|3d\s+product|product\s+commercial|product\s+model)\b', inst, re.IGNORECASE):
                metaphor_matched = ("target", "rotating_3d_product", "Product Showcase", "360-degree continuous isometric rotation with illumination pulse.")
            elif re.search(r'\b(?:shield|firewall|defense|zero-trust|security\s+barrier)\b', inst, re.IGNORECASE):
                metaphor_matched = ("shield", "energy_mesh_defensive_shield", "Security Mesh", "Hexagonal force-field ripple deflecting incoming trajectory pulses.")
            elif re.search(r'\b(?:server|datacenter|rack|cloud\s+infrastructure|cluster)\b', inst, re.IGNORECASE):
                metaphor_matched = ("server", "illuminated_server_rack_blade", "Infrastructure Rack", "Enterprise server blade sliding into rack with pulsing telemetry LEDs.")
            elif re.search(r'\b(?:terminal|console|code|syntax|developer)\b', inst, re.IGNORECASE):
                metaphor_matched = ("terminal", "high_contrast_developer_terminal", "Developer Terminal", "Rapid syntax-highlighted command execution with glowing cursor.")
            elif re.search(r'\b(?:packets|network|fiber|data\s+stream|conduit)\b', inst, re.IGNORECASE):
                metaphor_matched = ("packets", "pulsing_fiber_optic_data_packets", "Data Network", "Luminous photon packets traveling through optical fiber conduits.")
            elif re.search(r'\b(?:door|vault|lock|titanium\s+vault)\b', inst, re.IGNORECASE):
                metaphor_matched = ("door", "reinforced_vault_door_with_rotary_lock", "Vault Security", "Heavy rotary locking bolts securing into reinforced steel frame.")
            elif re.search(r'\b(?:coins|gold|cash|wealth|currency|financial)\b', inst, re.IGNORECASE):
                metaphor_matched = ("coins", "stacked_gold_bars_and_physical_cash", "Financial Wealth", "Physical stack of banknotes and bullion bars with count-up ledger.")
            elif re.search(r'\b(?:chains|chain\s+link|integration|partnership|handshake)\b', inst, re.IGNORECASE):
                metaphor_matched = ("chains", "interlocking_mechanical_chain_links", "Integration Chain", "Precision steel links snapping together under tension.")

            if metaphor_matched:
                meta_kw, vis_obj, concept, anim = metaphor_matched
                metaphor_detail = VisualMetaphorDetail(
                    concept=concept,
                    visual_object=vis_obj,
                    rationale=f"User instruction specified: {vis_obj}",
                    suggested_animation=anim,
                    confidence=1.0,
                    renderer_notes=f"Rendered via legacy {meta_kw} and rich object {vis_obj}"
                )
                target_scene.metaphor = meta_kw
                target_scene.metaphor_detail = metaphor_detail
                if target_scene.objects:
                    target_scene.objects[0].metaphor = meta_kw
                    target_scene.objects[0].properties["detailed_object"] = vis_obj
                    target_scene.objects[0].properties["animation_note"] = anim
                changes_applied["metaphor"] = meta_kw

        # 6. Object scale and animation
        if inst:
            scale_m = re.search(r'\bscale\s*(?:to|of|=|:)?\s*([0-9]+(?:\.[0-9]+)?)\b', inst, re.IGNORECASE)
            if scale_m and target_scene.objects:
                val = float(scale_m.group(1))
                if 0.2 <= val <= 4.0:
                    target_scene.objects[0].scale = val
                    changes_applied["object_scale"] = val
            elif re.search(r'\b(?:larger\s+object|bigger\s+object|scale\s+up|increase\s+scale)\b', inst, re.IGNORECASE):
                if target_scene.objects:
                    target_scene.objects[0].scale = min(2.5, round((target_scene.objects[0].scale or 1.0) * 1.3, 2))
                    changes_applied["object_scale"] = target_scene.objects[0].scale
            elif re.search(r'\b(?:smaller\s+object|scale\s+down|decrease\s+scale)\b', inst, re.IGNORECASE):
                if target_scene.objects:
                    target_scene.objects[0].scale = max(0.4, round((target_scene.objects[0].scale or 1.0) * 0.75, 2))
                    changes_applied["object_scale"] = target_scene.objects[0].scale

            if re.search(r'\b(?:slow\s+down\s+the\s+animation|slower\s+animation|slow\s+animation)\b', inst, re.IGNORECASE):
                target_scene.animation.duration = min(2.5, round((target_scene.animation.duration or 0.5) * 1.5, 2))
                if target_scene.objects:
                    target_scene.objects[0].animation_duration = target_scene.animation.duration
                changes_applied["animation_duration"] = target_scene.animation.duration
            elif re.search(r'\b(?:speed\s+up\s+the\s+animation|faster\s+animation|fast\s+animation)\b', inst, re.IGNORECASE):
                target_scene.animation.duration = max(0.2, round((target_scene.animation.duration or 0.5) * 0.65, 2))
                if target_scene.objects:
                    target_scene.objects[0].animation_duration = target_scene.animation.duration
                changes_applied["animation_duration"] = target_scene.animation.duration

            if re.search(r'\b(?:spring\s+animation|spring\s+in)\b', inst, re.IGNORECASE):
                target_scene.animation.entry_type = "spring_in"
                if target_scene.objects:
                    target_scene.objects[0].entry_animation = "spring_in"
                changes_applied["animation_entry"] = "spring_in"
            elif re.search(r'\b(?:fade\s+animation|fade\s+in)\b', inst, re.IGNORECASE):
                target_scene.animation.entry_type = "fade_slide_up"
                if target_scene.objects:
                    target_scene.objects[0].entry_animation = "fade_in"
                changes_applied["animation_entry"] = "fade_slide_up"
            elif re.search(r'\b(?:pulse\s+animation|pulse\s+loop)\b', inst, re.IGNORECASE):
                target_scene.animation.loop_type = "pulse"
                changes_applied["animation_loop"] = "pulse"

        # 7. Scene Transitions
        if inst:
            trans_m = re.search(
                r'\b(?:use\s+)?(slide_left|slide_right|slide_up|slide_down|zoom|scale|wipe|mask_circle|fade|cut)\s+transition\b',
                inst,
                re.IGNORECASE
            )
            if not trans_m:
                trans_m = re.search(
                    r'\btransition\s*(?:to|:)?\s*(slide_left|slide_right|slide_up|slide_down|zoom|scale|wipe|mask_circle|fade|cut)\b',
                    inst,
                    re.IGNORECASE
                )
            if trans_m:
                tr = trans_m.group(1).lower()
                target_scene.transitions.transition_in = tr
                changes_applied["transition_in"] = tr

        # 8. Style instructions
        if inst and any(k in inst.lower() for k in ["cinematic", "style", "lighting", "visual", "background", "camera", "dramatic", "metaphor"]):
            target_scene.style_instructions = inst
            changes_applied["style_instructions"] = inst

        return changes_applied

    async def regenerate_scene(
        self,
        scene_id: str,
        plan: ProductionPlanSchema,
        request: SceneRegenerateRequest,
        brief: Optional[CreativeBrief] = None
    ) -> SceneSchema:
        """
        Regenerates an individual scene in-place while keeping timing and neighboring scenes intact.
        Deterministic instruction interpretation updates relevant supported scene properties
        without appending visual instructions to narration.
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

        instructions = (request.instructions or "").strip()

        # Apply deterministic instruction interpretation to target scene
        self._interpret_and_apply_scene_instructions(
            target_scene=target_scene,
            instructions=instructions,
            request=request
        )

        # Rebuild claim provenance from the scene's current text and metaphor
        claim_brief = brief
        if claim_brief is None and plan.creative_brief is not None:
            try:
                claim_brief = plan.creative_brief if isinstance(plan.creative_brief, CreativeBrief)                     else CreativeBrief(**plan.creative_brief)
            except Exception:
                claim_brief = None
        is_cta_scene = target_scene.narrative_beat == "call_to_action"
        md = target_scene.metaphor_detail
        if isinstance(md, dict):
            meta_obj = md.get("visual_object") or target_scene.metaphor or "object"
            meta_concept = md.get("concept") or "Visual Metaphor"
        elif md is not None:
            meta_obj = getattr(md, "visual_object", None) or target_scene.metaphor or "object"
            meta_concept = getattr(md, "concept", None) or "Visual Metaphor"
        else:
            meta_obj = target_scene.metaphor or "object"
            meta_concept = "Visual Metaphor"
        new_claims = [ClaimAuditor.metaphor_claim(meta_obj, meta_concept)]
        new_claims.extend(ClaimAuditor.classify_text(target_scene.narration, claim_brief, location="narration", is_cta=is_cta_scene))
        new_claims.extend(ClaimAuditor.claims_for_typography(
            [(t.role, t.text) for t in target_scene.typography], claim_brief
        ))
        target_scene.claims = new_claims
        plan.claims = [c for sc in plan.storyboard for c in sc.claims]

        # Keep the script consistent with the storyboard
        if plan.script:
            if 0 <= target_idx < len(plan.script.beats):
                plan.script.beats[target_idx].narration = target_scene.narration
                plan.script.beats[target_idx].title = target_scene.title
            if target_idx == 0:
                plan.script.hook = target_scene.narration
            plan.script.full_narration = " ".join(sc.narration for sc in plan.storyboard)

        # Re-evaluate quality of overall plan
        quality = CreativePlanValidator.evaluate_quality(plan, brief=brief)
        plan.quality_report = quality

        return target_scene
