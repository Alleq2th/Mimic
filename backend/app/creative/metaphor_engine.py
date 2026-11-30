import re
from typing import Dict, Any, List, Optional, Tuple
from ..schemas.creative import VisualMetaphorDetail

# Comprehensive semantic taxonomy mapping conceptual domains to concrete visual representations
METAPHOR_TAXONOMY: Dict[str, Dict[str, Any]] = {
    "money_and_finance": {
        "keywords": [
            "money", "cash", "dollar", "wealth", "revenue", "profit", "billion", "million",
            "valuation", "invest", "investor", "capital", "fund", "funding", "cost", "burn",
            "budget", "expense", "crypto", "token", "balance", "asset", "liquidity", "margin",
            "stripe", "payment", "checkout", "pricing", "monetize", "dividend"
        ],
        "primary_object": "stacked_gold_bars_and_physical_cash",
        "objects": [
            {
                "name": "stacked_gold_bars_and_physical_cash",
                "legacy_fallback": "coins",
                "description": "Heavy physical stack of mint banknotes bound with an emerald currency strap next to weighted gold bullion bars.",
                "rationale": "Physical cash and bullion ground abstract financial value in tangible, heavyweight reality, signaling real wealth immediately.",
                "animation": "Stack drops into frame with heavy physical slam; count-up digital ledger increments above it with gold spark particles."
            },
            {
                "name": "fluctuating_financial_ticker_meter",
                "legacy_fallback": "coins",
                "description": "Precision high-frequency trading ticker gauge with emerald live-delta indicators and real-time ledger numbers.",
                "rationale": "Live financial metrics convey active liquidity and rapid profitability better than static currency symbols.",
                "animation": "Rapid numeric roll up from 0 to target revenue milestone, flashing green on every increment with sound tick."
            }
        ]
    },
    "security_and_privacy": {
        "keywords": [
            "security", "secure", "firewall", "protect", "defense", "shield", "safe", "vault",
            "lock", "padlock", "encryption", "auth", "authentication", "breach", "hack", "hacker",
            "malware", "vulnerability", "permission", "access", "biometric", "privacy", "gate",
            "barrier", "cyber", "threat", "zero-trust", "password", "token", "guard"
        ],
        "primary_object": "reinforced_vault_door_with_rotary_lock",
        "objects": [
            {
                "name": "reinforced_vault_door_with_rotary_lock",
                "legacy_fallback": "door",
                "description": "Heavy titanium bank vault door featuring visible mechanical interlocking locking bolts and biometric scanner.",
                "rationale": "A physical vault door communicates impenetrable barrier security far more visceral than a generic padlock icon.",
                "animation": "Massive three-point rotary wheel spins counter-clockwise; heavy titanium bolts slide into reinforced steel frame with solid lock sound."
            },
            {
                "name": "energy_mesh_defensive_shield",
                "legacy_fallback": "shield",
                "description": "Hexagonal glowing force-field barrier deflecting incoming hostile trajectory pulses.",
                "rationale": "Visualizes active threat neutralization and firewall protection in real-time.",
                "animation": "Hostile red trajectory strikes the barrier; hexagonal grid flashes bright cyan and ripples energy outwards into safe dissipation."
            }
        ]
    },
    "growth_and_scaling": {
        "keywords": [
            "growth", "grow", "scale", "scaling", "expand", "expansion", "hockey-stick", "multiply",
            "skyrocket", "exponential", "rise", "climb", "acceleration", "hypergrowth", "progress",
            "advance", "increase", "spike", "peak", "upside", "compound", "surge", "milestone"
        ],
        "primary_object": "rising_stepped_graph_columns",
        "objects": [
            {
                "name": "rising_stepped_graph_columns",
                "legacy_fallback": "target",
                "description": "Architectural series of ascending geometric columns stepping upwards with neon milestone flags and percentage badges.",
                "rationale": "Physical 3D column elevation visually proves momentum and verifiable compounding growth without ambiguity.",
                "animation": "Columns erupt upwards sequentially from bottom-to-top with spring dampening; glowing trajectory line draws across their summits."
            },
            {
                "name": "expanding_geometric_tower",
                "legacy_fallback": "server",
                "description": "Modular skyscraper tower assembling new levels rapidly from a solid foundation.",
                "rationale": "Demonstrates structural capacity scaling to support massive enterprise load.",
                "animation": "Floors drop onto the building in fast rhythmic succession, expanding outward and locking together."
            }
        ]
    },
    "infrastructure_and_cloud": {
        "keywords": [
            "server", "cloud", "backend", "datacenter", "cluster", "host", "hosting", "kubernetes",
            "docker", "infrastructure", "devops", "compute", "database", "sql", "postgres", "redis",
            "node", "cpu", "gpu", "hardware", "pipeline", "architecture", "microservice", "deploy"
        ],
        "primary_object": "illuminated_server_rack_blade",
        "objects": [
            {
                "name": "illuminated_server_rack_blade",
                "legacy_fallback": "server",
                "description": "Dark matte enterprise server rack with glowing LED telemetry arrays, hot-swappable drives, and active cooling exhaust.",
                "rationale": "Grounds invisible cloud operations into enterprise-grade heavy compute hardware.",
                "animation": "High-density server blade slides smoothly into the rack bay; status LEDs pulse from amber warming up to steady high-performance blue."
            },
            {
                "name": "distributed_database_cylinder_matrix",
                "legacy_fallback": "server",
                "description": "Stacked luminous storage cylinders synchronized with optical data rings.",
                "rationale": "Represents reliable data persistence and distributed low-latency database queries.",
                "animation": "Platters rotate in counter-phase; luminous horizontal rings scan up and down as queries execute."
            }
        ]
    },
    "data_transfer_and_network": {
        "keywords": [
            "packet", "data", "traffic", "network", "transfer", "stream", "streaming", "bandwidth",
            "latency", "api", "rest", "graphql", "websocket", "protocol", "transmission", "signal",
            "fiber", "wire", "pipe", "flow", "routing", "router", "endpoint", "dispatch", "sync"
        ],
        "primary_object": "pulsing_fiber_optic_data_packets",
        "objects": [
            {
                "name": "pulsing_fiber_optic_data_packets",
                "legacy_fallback": "packets",
                "description": "Luminous photon packets traveling through transparent fiber conduit tubes between client and host terminals.",
                "rationale": "Shows velocity, protocol handshake, and instant throughput without abstract confusion.",
                "animation": "Packets accelerate from left terminal, pulse through central conduit, and burst into golden confirmation checkmark at destination."
            },
            {
                "name": "interconnected_mesh_constellation",
                "legacy_fallback": "packets",
                "description": "Geometric network topology where every node dynamically routes traffic around congested paths.",
                "rationale": "Visualizes decentralized resilience and dynamic load-balancing.",
                "animation": "Lines illuminate sequentially connecting nodes; traffic particles flow around bottleneck obstacles."
            }
        ]
    },
    "business_and_connection": {
        "keywords": [
            "business", "connect", "connection", "partner", "partnership", "integration", "integrate",
            "team", "collaborate", "contract", "deal", "ecosystem", "syndicate", "b2b", "sales",
            "client", "customer", "link", "relationship", "network", "handshake", "agreement"
        ],
        "primary_object": "interlocking_mechanical_chain_links",
        "objects": [
            {
                "name": "interlocking_mechanical_chain_links",
                "legacy_fallback": "chains",
                "description": "Precision machined carbon steel chain links snapping together under tension to form an unbreakable bond.",
                "rationale": "Interlocking physical links make the strength of partnership and API integration immediately evident.",
                "animation": "Two opposite links enter from left and right, snap together with a spark flash, and pull taut."
            },
            {
                "name": "biometric_handshake_interface",
                "legacy_fallback": "door",
                "description": "Futuristic tactile dual-pad interface confirming mutual consensus and cryptographic signature.",
                "rationale": "Represents mutual trust, closed contracts, and verified commercial agreements.",
                "animation": "Dual signature rings complete their circles, lock into an emblem, and emit an outward ripple."
            }
        ]
    },
    "time_urgency_and_speed": {
        "keywords": [
            "time", "speed", "fast", "urgent", "urgency", "countdown", "deadline", "clock", "hour",
            "minute", "second", "instant", "millisecond", "quick", "rush", "now", "stopwatch",
            "timer", "accelerate", "latency", "delay", "frictionless", "zero-lag"
        ],
        "primary_object": "precision_split_second_chronometer",
        "objects": [
            {
                "name": "precision_split_second_chronometer",
                "legacy_fallback": "target",
                "description": "High-contrast digital/analog hybrid chronometer with glowing radial countdown sweep and millisecond readout.",
                "rationale": "Concrete time measurement creates physiological urgency and highlights extreme speed.",
                "animation": "Radial sweep hand spins rapidly; millisecond counter blurs down before snapping to 00:00:01 with high-impact stop."
            },
            {
                "name": "speedometer_redline_gauge",
                "legacy_fallback": "target",
                "description": "Aviation-style pressure gauge whose needle pegs past the threshold into the high-performance zone.",
                "rationale": "Shows maximum throughput, peak velocity, and zero lag.",
                "animation": "Needle shakes with tension and sweeps from idle to maximum redline."
            }
        ]
    },
    "product_quality_and_precision": {
        "keywords": [
            "quality", "precision", "craft", "design", "detail", "premium", "luxury", "hardware",
            "engineering", "spec", "accuracy", "flawless", "perfection", "grade", "reveal", "inspect",
            "microscope", "measurement", "tolerance", "materials", "titanium", "glass", "finish"
        ],
        "primary_object": "precision_laser_surface_scanner",
        "objects": [
            {
                "name": "precision_laser_surface_scanner",
                "legacy_fallback": "target",
                "description": "Ultra-fine emerald scanning beam passing over a manufactured component revealing micron-level wireframe geometry.",
                "rationale": "Demonstrates exacting technical precision and uncompromising engineering rigor.",
                "animation": "Horizontal laser sheet sweeps down the subject; illuminated blueprint crosshairs reveal internal sub-assemblies."
            },
            {
                "name": "exploded_assembly_wireframe",
                "legacy_fallback": "terminal",
                "description": "Layered mechanical breakdown floating in zero-gravity with callout labels identifying each precision component.",
                "rationale": "Exploded views prove internal engineering superiority and deep product craftsmanship.",
                "animation": "Component smoothly separates into floating sub-layers, rotates 15 degrees, and magnetically snaps back together."
            }
        ]
    },
    "ai_and_automation": {
        "keywords": [
            "ai", "artificial intelligence", "model", "llm", "neural", "synapse", "agent", "agents",
            "automation", "automate", "autonomous", "machine learning", "algorithm", "intelligence",
            "brain", "reasoning", "prompt", "vector", "embedding", "gpt", "weights", "inference"
        ],
        "primary_object": "neural_synapse_core_reactor",
        "objects": [
            {
                "name": "neural_synapse_core_reactor",
                "legacy_fallback": "terminal",
                "description": "Luminous neural node sphere with dendritic fiber pulses transmitting reasoning pathways through 3D space.",
                "rationale": "Visualizes non-linear machine reasoning and active synthetic cognition beyond simple code lines.",
                "animation": "Synaptic nodes ignite with golden neural impulses; interconnected pathways fire synchronously into a single insight flare."
            },
            {
                "name": "automated_assembly_pipeline_conduit",
                "legacy_fallback": "server",
                "description": "Automated magnetic track where tasks are processed, transformed, and validated with zero human intervention.",
                "rationale": "Directly illustrates autonomous multi-step agent pipelines taking action.",
                "animation": "Input block enters conveyor, receives three simultaneous laser transformations, and exits fully finished."
            }
        ]
    },
    "coding_and_engineering": {
        "keywords": [
            "code", "coding", "developer", "engineer", "terminal", "console", "command", "git",
            "commit", "deploy", "build", "script", "python", "typescript", "rust", "function",
            "syntax", "repo", "github", "bug", "debugging", "ide", "compiler"
        ],
        "primary_object": "high_contrast_developer_terminal",
        "objects": [
            {
                "name": "high_contrast_developer_terminal",
                "legacy_fallback": "terminal",
                "description": "Dark acrylic floating code terminal window featuring syntax-highlighted commands and pulsing command cursor.",
                "rationale": "The developer terminal is the sacred workspace of software builders, establishing instant technical credibility.",
                "animation": "Rapid typewriter character generation; execution command triggers green compilation success checkmark."
            }
        ]
    }
}


class MetaphorEngine:
    """Intelligent semantic visual metaphor selector matching abstract ideas to concrete physical representations."""

    @classmethod
    def select_metaphor(
        cls,
        text: str,
        topic: Optional[str] = None,
        narrative_beat: Optional[str] = None
    ) -> VisualMetaphorDetail:
        """
        Analyzes the combined text, topic, and narrative beat to select the most impactful
        concrete visual metaphor with explainable rationale and motion choreography.
        """
        combined = f"{topic or ''} {text} {narrative_beat or ''}".lower()
        
        best_domain: Optional[str] = None
        highest_score = 0
        matched_keywords: List[str] = []

        for domain, data in METAPHOR_TAXONOMY.items():
            score = 0
            curr_matched = []
            for kw in data["keywords"]:
                # Check for word boundary matches
                pattern = r'\b' + re.escape(kw) + r'\b'
                matches = len(re.findall(pattern, combined))
                if matches > 0:
                    score += matches * (2 if len(kw) > 5 else 1)
                    curr_matched.append(kw)
            
            if score > highest_score:
                highest_score = score
                best_domain = domain
                matched_keywords = curr_matched

        # Default fallback domain based on narrative beat or technical default
        if not best_domain or highest_score == 0:
            if narrative_beat == "hook":
                best_domain = "time_urgency_and_speed"
            elif narrative_beat == "problem_statement":
                best_domain = "security_and_privacy"
            elif narrative_beat in ("core_mechanism", "solution"):
                best_domain = "infrastructure_and_cloud"
            elif narrative_beat == "proof_point":
                best_domain = "growth_and_scaling"
            elif narrative_beat == "call_to_action":
                best_domain = "business_and_connection"
            else:
                best_domain = "infrastructure_and_cloud"

        domain_data = METAPHOR_TAXONOMY[best_domain]
        # Choose primary or secondary object depending on narrative beat
        objs = domain_data["objects"]
        selected_obj = objs[0]
        if len(objs) > 1 and narrative_beat in ("proof_point", "problem_statement"):
            selected_obj = objs[1]

        confidence = min(0.98, 0.70 + (highest_score * 0.05)) if highest_score > 0 else 0.75
        concept_name = best_domain.replace("_", " ").title()

        return VisualMetaphorDetail(
            concept=concept_name,
            visual_object=selected_obj["name"],
            rationale=selected_obj["rationale"],
            suggested_animation=selected_obj["animation"],
            confidence=confidence,
            renderer_notes=f"Legacy Pillow renders as '{selected_obj['legacy_fallback']}'; full 3D/Remotion shader renders as '{selected_obj['name']}'."
        )

    @classmethod
    def get_legacy_metaphor_keyword(cls, metaphor_detail_or_text: Any) -> str:
        """
        Maps a rich metaphor or freeform text into one of the 8 legacy Pillow renderer keys:
        'door', 'shield', 'server', 'packets', 'terminal', 'target', 'coins', 'chains'.
        Ensures 100% backward compatibility with the existing Pillow rendering engine.
        """
        if isinstance(metaphor_detail_or_text, VisualMetaphorDetail):
            obj_name = metaphor_detail_or_text.visual_object
            for domain_data in METAPHOR_TAXONOMY.values():
                for obj in domain_data["objects"]:
                    if obj["name"] == obj_name:
                        return obj["legacy_fallback"]
            # Fallback to concept keyword search
            text_to_search = f"{metaphor_detail_or_text.concept} {metaphor_detail_or_text.visual_object}"
        else:
            text_to_search = str(metaphor_detail_or_text or "")

        text_lower = text_to_search.lower()
        if any(w in text_lower for w in ["door", "vault", "lock", "access", "gate", "entry", "barrier"]):
            return "door"
        if any(w in text_lower for w in ["shield", "firewall", "protect", "defense", "secure", "safe"]):
            return "shield"
        if any(w in text_lower for w in ["server", "cloud", "host", "datacenter", "cluster", "rack", "database"]):
            return "server"
        if any(w in text_lower for w in ["packet", "data", "send", "receive", "traffic", "network", "stream", "fiber"]):
            return "packets"
        if any(w in text_lower for w in ["terminal", "code", "hack", "script", "syntax", "console", "command"]):
            return "terminal"
        if any(w in text_lower for w in ["target", "scan", "laser", "precision", "clock", "timer", "speed", "gauge"]):
            return "target"
        if any(w in text_lower for w in ["coin", "money", "cash", "dollar", "profit", "revenue", "grow", "valuation"]):
            return "coins"
        if any(w in text_lower for w in ["chain", "link", "connect", "integrate", "partner", "handshake"]):
            return "chains"
        
        return "terminal"
