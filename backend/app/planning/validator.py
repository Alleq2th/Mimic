import re
from typing import List, Dict, Optional, Any
from ..schemas.production_plan import ProductionPlanSchema
from ..schemas.creative import CreativeBrief, PlanQualityScore
from ..core.errors import ValidationError
from .claims import ClaimAuditor, split_sentences
from ..schemas.claims import ClaimCategory, ClaimVerificationStatus, ClaimSourceType, MATERIAL_CATEGORIES


class CreativePlanValidator:
    """
    Validates production plans against structural constraints and evaluates
    creative quality and factual reliability using objective rubrics.
    Distinguishes structural validity, creative quality, factual reliability, and evidence coverage.
    """

    TARGET_WPM_MIN = 120.0
    TARGET_WPM_MAX = 175.0

    GENERIC_HOOK_PATTERNS = [
        r"\bhere is how you actually master\b",
        r"\bmaster .+ starting from zero\b",
        r"\bwith zero fluff\b",
        r"\bstop doing .+ the wrong way\b",
        r"\beveryone is talking about .+ but nobody explains\b",
        r"\bthis one trick will change\b",
        r"\bwelcome back to another video\b",
        r"\bin this video we will discuss\b",
        r"\btoday we are diving deep into\b",
        r"\bwhat if i told you\b"
    ]

    GENERIC_FILLER_PATTERNS = [
        r"\blet's dive deep into\b",
        r"\bit's actually pretty simple\b",
        r"\bas we all know\b",
        r"\bat the end of the day\b",
        r"\bday 1 from zero\b"
    ]

    UNSUPPORTED_CLAIMS_PATTERNS = [
        r"\b100\s*%",
        r"\bzero\s+(error|downtime|defect|risk|bugs?|breach|latency)",
        r"\beliminates?\s+(100%|all\s+error|all\s+risk|manual\s+bookkeeping)",
        r"\bmultiplies\s+by\s+\d+x",
        r"\bguaranteed\s+(profit|returns?|success|yield)",
        r"\bnever\s+fail",
        r"\binfinite\s+scale",
        r"\b(rates?\s+)?drop(s)?\s+to\s+zero",
        r"\bunhackable\b",
        r"\b100%\s+secure\b",
        r"\bsoc\s*2\b",
        r"\bhipaa\b",
        r"\biso\s*27001\b"
    ]

    CLAIM_CATEGORIES = {
        "unsupported_guarantee": [
            r"\bguarantees?\b",
            r"\bguaranteed\b",
            r"\b100\s*%",
            r"\bzero\s+(downtime|error|defect|risk|bugs?|failures?|breaches?)\b",
            r"\brisk-?free\b",
            r"\beliminate(s|d)?\s+all\b",
            r"\bnever\s+fail\b",
            r"\binfallible\b",
            r"\balways\s+succeed\b",
            r"\bfoolproof\b"
        ],
        "financial_returns": [
            r"\bdoubles?\s+(your\s+)?returns?\b",
            r"\bsaves?\s+\d+[\d.]*\s*%\b",
            r"\b10x\s+(roi|returns?|profit)\b",
            r"\bguaranteed\s+(profit|returns?|yield)\b",
            r"\bget\s+rich\b",
            r"\brisk-free\s+(yield|income)\b",
            r"\bexponential\s+gains?\b",
            r"\bunbeatable\s+yield\b"
        ],
        "performance_improvement": [
            r"\b\d+x\s+(throughput|speed|performance|faster)\b",
            r"\binstant(aneous)?\s+latency\b",
            r"\bsub-millisecond\b",
            r"\bzero\s+latency\b",
            r"\binfinite(ly)?\s+scalable?\b"
        ],
        "security_compliance": [
            r"\bunhackable\b",
            r"\b100\s*%\s*secure\b",
            r"\bzero\s+breach(es)?\b",
            r"\bbulletproof\s+security\b",
            r"\bimpenetrable\b",
            r"\bsoc\s*2(\s*certified|\s*type\s*ii)?\b",
            r"\bhipaa(\s*compliant)?\b",
            r"\biso\s*27001\b",
            r"\bgdpr\s*certified\b",
            r"\bpci-?dss\s*level\s*1\b"
        ],
        "customer_evidence": [
            r"\b\d+[\d,]*\+?\s*(users|customers|teams|enterprises|companies|developers|downloads)\b",
            r"\b\d+\s*%\s*satisfaction\b",
            r"\brated\s+#?1\b",
            r"\bworld's\s+#?1\b"
        ],
        "medical_legal_claim": [
            r"\bcures?\b",
            r"\bprevents?\s+(disease|carpal\s+tunnel|injury|chronic\s+pain)\b",
            r"\bfda\s+approved\b",
            r"\bclinically\s+proven\b",
            r"\blegally\s+binding\s+guarantee\b"
        ]
    }

    @classmethod
    def _is_claim_supported(cls, matched_text: str, category: str, brief: Optional[CreativeBrief]) -> bool:
        """
        Backward-compatible helper. Support now requires phrase-level evidence from
        verified claims, explicit features or the prompt; matching individual words
        (or the topic name) is not support.
        """
        if not brief:
            return False
        return ClaimAuditor.find_support(matched_text, brief) is not None

    # ------------------------------------------------------------------
    # Factual audit (Task 03.2.1)
    # ------------------------------------------------------------------
    HIGH_RISK = {ClaimCategory.FINANCIAL_OUTCOME.value, ClaimCategory.SECURITY_COMPLIANCE.value,
                 ClaimCategory.MEDICAL_LEGAL.value}
    MEDIUM_RISK = {ClaimCategory.PERFORMANCE_METRIC.value, ClaimCategory.CUSTOMER_EVIDENCE.value}

    @staticmethod
    def _text_units(plan: ProductionPlanSchema) -> List[Dict[str, Any]]:
        """
        Every place a plan asserts something: scene narration, titles, badges,
        keyphrases and typography; script title, hook, every beat title and
        narration, CTA and full_narration. Identical text in several locations is
        one unit (audited and scored once) that lists all of its locations.
        """
        raw: List[tuple] = []
        for sc in plan.storyboard or []:
            for sent in split_sentences(sc.narration or ""):
                raw.append((sent, f"{sc.scene_id}:narration", "narration"))
            if sc.title:
                raw.append((sc.title, f"{sc.scene_id}:title", "on_screen"))
            if sc.badge:
                raw.append((sc.badge, f"{sc.scene_id}:badge", "on_screen"))
            if sc.keyphrase:
                raw.append((sc.keyphrase, f"{sc.scene_id}:keyphrase", "on_screen"))
            for t in sc.typography or []:
                if t.text:
                    raw.append((t.text, f"{sc.scene_id}:typography:{t.role}", "on_screen"))
        script = plan.script
        if script:
            if script.title:
                raw.append((script.title, "script.title", "script"))
            for sent in split_sentences(script.hook or ""):
                raw.append((sent, "script.hook", "script"))
            for b in script.beats or []:
                if b.title:
                    raw.append((b.title, f"script.{b.beat_id}:title", "script"))
                for sent in split_sentences(b.narration or ""):
                    raw.append((sent, f"script.{b.beat_id}", "script"))
            for sent in split_sentences(script.cta or ""):
                raw.append((sent, "script.cta", "script"))
            for sent in split_sentences(getattr(script, "full_narration", "") or ""):
                raw.append((sent, "script.full_narration", "script"))

        units: Dict[str, Dict[str, Any]] = {}
        for text, loc, kind in raw:
            key = re.sub(r"\s+", " ", text.strip().lower()).rstrip(".!?")
            if not key:
                continue
            u = units.setdefault(key, {"text": text.strip(), "locations": [], "kinds": set()})
            if loc not in u["locations"]:
                u["locations"].append(loc)
            u["kinds"].add(kind)
        return list(units.values())

    @classmethod
    def _audit_structured_claims(cls, plan: ProductionPlanSchema, brief) -> List[Dict[str, Any]]:
        records = []
        for sc in plan.storyboard or []:
            for c in sc.claims or []:
                records.append((sc.scene_id, c))
        for c in plan.claims or []:
            records.append(("plan", c))

        issues: List[Dict[str, Any]] = []
        seen = set()

        def add(kind, c, where, msg):
            key = (kind, c.claim_text)
            if key not in seen:
                seen.add(key)
                issues.append({"kind": kind, "claim_text": c.claim_text, "where": where, "message": msg})

        cta_kinds = ["cta"]
        for where, c in records:
            status, source, cat = c.verification_status, c.source_type, c.claim_category
            ref = (c.supporting_reference or "").strip()
            if ref == "brief.topic" or ref.startswith("brief.topic"):
                if status in ("user_supplied", "verified") or cat in {m.value for m in MATERIAL_CATEGORIES}:
                    add("topic_used_as_evidence", c, where,
                        "Claim cites brief.topic as evidence; a topic name does not establish any capability or fact.")
            if source == ClaimSourceType.USER_BRIEF_INFERRED.value and status in ("user_supplied", "verified"):
                add("inferred_marked_user_supplied", c, where,
                    "Claim is inferred but labelled as user-supplied/verified.")
            if status == "verified":
                if ClaimAuditor.find_support(c.claim_text, brief, kinds=["verified"]) is None:
                    add("verified_without_evidence", c, where,
                        "Claim is labelled verified but no verified claim in the brief supports it.")
            elif status == "user_supplied":
                is_cta = cat == ClaimCategory.CALL_TO_ACTION.value
                ev = ClaimAuditor.find_support(
                    c.claim_text, brief,
                    kinds=["verified", "explicit_feature", "prompt"] + (cta_kinds if is_cta else []),
                )
                if ev is None:
                    add("user_supplied_without_evidence", c, where,
                        "Claim is labelled user-supplied but no brief feature, prompt text or verified claim supports it.")
            if cat == ClaimCategory.HYPOTHETICAL_EXAMPLE.value and not ClaimAuditor.has_hypothetical_framing(c.claim_text):
                add("factual_text_labelled_hypothetical", c, where,
                    "Text without hypothetical framing is labelled as a hypothetical example.")
            if cat == ClaimCategory.CREATIVE_METAPHOR.value and not c.claim_text.startswith("Visual metaphor:"):
                if ClaimAuditor.detect(c.claim_text, brief):
                    add("metaphor_contains_material_claim", c, where,
                        "A material factual assertion is labelled as a creative metaphor.")

        issues.extend(cls._reconcile_claim_records(plan, brief, seen))
        return issues

    # ------------------------------------------------------------------
    # Task 03.2.2: reconcile claim records with the plan's actual content
    # ------------------------------------------------------------------
    @staticmethod
    def _norm(text: Optional[str]) -> str:
        return re.sub(r"\s+", " ", (text or "").strip().lower()).rstrip(".!?")

    @classmethod
    def _scene_location_texts(cls, sc, plan) -> Dict[str, List[str]]:
        texts: Dict[str, List[str]] = {
            "narration": [sc.narration or ""],
            "title": [sc.title or ""],
            "badge": [sc.badge or ""],
            "keyphrase": [sc.keyphrase or ""],
        }
        for t in sc.typography or []:
            texts.setdefault(f"typography:{t.role}", []).append(t.text or "")
        md = getattr(sc, "metaphor_detail", None)
        if md is not None:
            vo = md.get("visual_object") if isinstance(md, dict) else getattr(md, "visual_object", None)
            co = md.get("concept") if isinstance(md, dict) else getattr(md, "concept", None)
            texts["visual"] = [f"Visual metaphor: {vo} represents {co}"]
        return texts

    @classmethod
    def _script_location_texts(cls, plan) -> Dict[str, List[str]]:
        script = plan.script
        if not script:
            return {}
        texts: Dict[str, List[str]] = {
            "script.title": [script.title or ""],
            "script.hook": [script.hook or ""],
            "script.cta": [script.cta or ""],
            "script.full_narration": [getattr(script, "full_narration", "") or ""],
        }
        for b in script.beats or []:
            texts[f"script.{b.beat_id}"] = [b.narration or ""]
            texts[f"script.{b.beat_id}:title"] = [b.title or ""]
        return texts

    @classmethod
    def _text_in(cls, claim_text: str, candidates: List[str]) -> bool:
        needle = cls._norm(claim_text)
        if not needle:
            return False
        return any(needle in cls._norm(c) for c in candidates if c)

    @classmethod
    def _reconcile_claim_records(cls, plan: ProductionPlanSchema, brief, seen: set) -> List[Dict[str, Any]]:
        issues: List[Dict[str, Any]] = []

        def add(kind, text, where, msg):
            key = (kind, text, where)
            if key not in seen:
                seen.add(key)
                issues.append({"kind": kind, "claim_text": text, "where": where, "message": msg})

        script_texts = cls._script_location_texts(plan)
        scene_texts = {sc.scene_id: cls._scene_location_texts(sc, plan) for sc in plan.storyboard or []}
        all_texts: List[str] = []
        for loc_map in list(scene_texts.values()) + [script_texts]:
            for vals in loc_map.values():
                all_texts.extend(vals)

        def check_location(c, where, loc_map):
            loc = (c.location or "").strip()
            if not cls._text_in(c.claim_text, all_texts):
                add("stale_claim_record", c.claim_text, where,
                    "Claim record describes text that no longer appears anywhere in the plan.")
                return
            if not loc:
                return
            if loc.startswith("script."):
                cand = script_texts.get(loc)
            elif loc_map is not None:
                cand = loc_map.get(loc)
            else:
                # plan-level record: the location may be in any scene
                cand = [t for m in scene_texts.values() for t in m.get(loc, [])]
            if cand is None:
                add("claim_location_mismatch", c.claim_text, where,
                    f"Claim record names location '{loc}', which does not exist.")
            elif not cls._text_in(c.claim_text, cand):
                add("claim_location_mismatch", c.claim_text, where,
                    f"Claim text does not appear at its stated location '{loc}'.")

        def check_record(c, where):
            cat, status = c.claim_category, c.verification_status
            ref = (c.supporting_reference or "").strip()
            # Evidence a record cites must be the brief's own text and must support it.
            if (c.supporting_evidence or (ref.startswith("brief.") and not ref.startswith("brief.topic"))) and brief is not None:
                ok, reason = ClaimAuditor.evidence_supports(c.claim_text, brief, ref, c.supporting_evidence)
                if not ok:
                    msgs = {
                        "reference_unresolvable": f"Claim cites '{ref or 'no reference'}', which does not resolve to brief content.",
                        "evidence_not_in_reference": "Claim's supporting_evidence is not the text at its supporting_reference.",
                        "unrelated_evidence": "Claim's attached evidence does not support the claim text.",
                        "evidence_does_not_cover_claim": "Claim asserts more than its attached evidence establishes.",
                    }
                    kind = "unrelated_evidence" if reason in ("unrelated_evidence", "evidence_does_not_cover_claim") \
                        else "evidence_reference_mismatch"
                    add(kind, c.claim_text, where, msgs[reason])
            if c.claim_text.startswith("Visual metaphor:"):
                return
            recomputed = ClaimAuditor.classify_sentence(c.claim_text, brief, is_cta=(cat == "call_to_action"))
            material_now = ClaimCategory(recomputed.claim_category) in MATERIAL_CATEGORIES
            material_rec = ClaimCategory(cat) in MATERIAL_CATEGORIES
            if material_now and not material_rec and cat not in ("creative_metaphor",):
                add("category_understates_claim", c.claim_text, where,
                    f"Claim is labelled '{cat}' but its text makes a material {recomputed.claim_category} assertion.")
            if material_rec and status == "creative_license":
                add("material_claim_marked_creative_license", c.claim_text, where,
                    "A material factual claim is marked as creative license.")
            if status == "flagged_unsupported" and recomputed.verification_status in ("user_supplied", "verified") \
                    and not material_rec:
                add("status_inconsistent", c.claim_text, where,
                    "Claim status and category disagree with what its text and evidence establish.")

        scene_record_texts = set()
        scene_record_dumps = set()
        for sc in plan.storyboard or []:
            dup = set()
            for c in sc.claims or []:
                key = (cls._norm(c.claim_text), c.location or "")
                if key in dup:
                    add("duplicate_claim_record", c.claim_text, sc.scene_id,
                        "The same claim is recorded more than once at the same location.")
                dup.add(key)
                scene_record_texts.add(cls._norm(c.claim_text))
                scene_record_dumps.add(c.model_dump_json())
                check_location(c, sc.scene_id, scene_texts.get(sc.scene_id))
                check_record(c, sc.scene_id)
        for c in plan.claims or []:
            # Plan-level records that mirror a scene record exactly were checked above.
            if c.model_dump_json() not in scene_record_dumps:
                check_location(c, "plan", None)
                check_record(c, "plan")

        # Every material assertion in the plan needs a claim record.
        record_texts = scene_record_texts | {cls._norm(c.claim_text) for c in plan.claims or []}
        for unit in cls._text_units(plan):
            key = cls._norm(unit["text"])
            if key in record_texts:
                continue
            is_cta = "script.cta" in unit["locations"]
            a = ClaimAuditor.assess(unit["text"], brief, is_cta=is_cta)
            if a.is_material:
                add("claim_missing_from_provenance", unit["text"], ", ".join(unit["locations"]),
                    "Material assertion has no structured claim record.")
        return issues

    @classmethod
    def validate_plan_structure(
        cls,
        plan: ProductionPlanSchema,
        target_duration: Optional[float] = None
    ) -> List[str]:
        """
        Performs strict structural validation on a production plan.
        Raises ValidationError if any hard requirement is violated.
        Keeps structural validation strictly separate from creative quality evaluation.
        """
        errors = []

        if not plan.storyboard or len(plan.storyboard) == 0:
            errors.append("Production plan must contain at least one storyboard scene.")

        # Check stable and unique scene IDs
        seen_ids = set()
        for idx, scene in enumerate(plan.storyboard or []):
            if not scene.scene_id or not scene.scene_id.strip():
                errors.append(f"Scene at index {idx} has an empty scene_id.")
            elif scene.scene_id in seen_ids:
                errors.append(f"Duplicate scene_id '{scene.scene_id}' detected at index {idx}.")
            seen_ids.add(scene.scene_id)

            if scene.duration <= 0.5:
                errors.append(f"Scene '{scene.scene_id}' duration ({scene.duration}s) must be greater than 0.5 seconds.")
            if scene.duration > 60.0:
                errors.append(f"Scene '{scene.scene_id}' duration ({scene.duration}s) exceeds maximum 60 seconds per scene.")

            if not scene.title or not scene.title.strip():
                errors.append(f"Scene '{scene.scene_id}' is missing a title.")

            if not scene.narration or not scene.narration.strip():
                errors.append(f"Scene '{scene.scene_id}' is missing narration voiceover text.")

        # Check total duration alignment
        total_duration = sum(sc.duration for sc in (plan.storyboard or []))
        if target_duration and abs(total_duration - target_duration) > 2.0:
            errors.append(f"Total scene durations ({total_duration:.2f}s) deviate from target duration ({target_duration:.2f}s).")

        # Check script consistency
        if not plan.script or not plan.script.beats:
            errors.append("Production plan must include a valid script with defined beats.")

        # Check creative direction
        if not plan.creative_direction or not plan.creative_direction.topic:
            errors.append("Creative direction must have a defined topic.")

        if errors:
            raise ValidationError(
                message=f"Plan structure validation failed with {len(errors)} error(s): {'; '.join(errors)}",
                details={"errors": errors}
            )

        return errors

    @classmethod
    def evaluate_quality(
        cls,
        plan: ProductionPlanSchema,
        brief: Optional[Any] = None
    ) -> PlanQualityScore:
        """
        Evaluates a production plan across creative, structural, and factual dimensions:
        - Structural validity
        - Creative quality (hook strength, narrative coherence, scene progression, visual relevance, metaphor quality, brand consistency, timing, CTA relevance)
        - Factual reliability (penalizes unsupported claims, unverified metrics, fake compliance or guarantees)
        - Evidence coverage (measures grounding in user-supplied brief facts)
        """
        scenes = plan.storyboard or []
        total_scenes = len(scenes)
        if isinstance(brief, dict):
            try:
                brief = CreativeBrief(**brief)
            except Exception:
                brief = None

        target_dur = (brief.target_duration_seconds if brief else plan.target_duration_seconds) or 30.0
        total_dur = sum(sc.duration for sc in scenes)
        duration_delta = abs(total_dur - target_dur)

        topic = (brief.topic if brief else "") or ""
        topic_words = set(re.findall(r"\b\w+\b", topic.lower()))
        topic_words_sig = {w for w in topic_words if len(w) > 3 and w not in {"with", "that", "this", "from", "your", "what", "how"}}

        warnings: List[str] = []
        recommendations: List[str] = []

        # ---------------------------------------------------------
        # 1. Structural Validity Check
        # ---------------------------------------------------------
        structural_errors = []
        if total_scenes == 0:
            structural_errors.append("Empty storyboard scenes.")
        if duration_delta > 2.0:
            structural_errors.append(f"Duration delta exceeds tolerance ({duration_delta:.2f}s > 2.0s).")
        structural_valid = len(structural_errors) == 0

        # ---------------------------------------------------------
        # 2. Timing Accuracy Score (0 - 100)
        # ---------------------------------------------------------
        if duration_delta <= 0.05:
            timing_score = 100.0
        elif duration_delta <= 0.5:
            timing_score = 90.0
        elif duration_delta <= 1.0:
            timing_score = 75.0
            warnings.append(f"Scene duration delta ({duration_delta:.2f}s) slightly deviates from target ({target_dur}s).")
        else:
            timing_score = max(20.0, 100.0 - (duration_delta * 25.0))
            warnings.append(f"Significant duration mismatch: total {total_dur:.2f}s vs target {target_dur}s.")

        # Calculate Speaking Pace (WPM)
        total_words = 0
        scene_wpms = []
        for sc in scenes:
            words = len(re.findall(r"\b\w+\b", sc.narration))
            total_words += words
            wpm = (words / max(1.0, sc.duration)) * 60.0
            scene_wpms.append(wpm)

        overall_wpm = (total_words / max(1.0, total_dur)) * 60.0
        if overall_wpm < cls.TARGET_WPM_MIN:
            warnings.append(f"Narrator pacing ({overall_wpm:.1f} WPM) is slow (<120 WPM).")
            recommendations.append("Increase script density so narration feels energetic and dynamic.")
            timing_score = max(35.0, timing_score - 15.0)
        elif overall_wpm > cls.TARGET_WPM_MAX:
            warnings.append(f"Narrator pacing ({overall_wpm:.1f} WPM) is too fast (>175 WPM) for viewer comprehension.")
            recommendations.append("Trim narration word count or increase scene duration to avoid rushed speech.")
            timing_score = max(35.0, timing_score - 20.0)

        # ---------------------------------------------------------
        # 3. Hook Strength Score (0 - 100)
        # ---------------------------------------------------------
        hook_score = 50.0
        if total_scenes > 0:
            first_scene = scenes[0]
            first_narration = first_scene.narration.lower()
            first_title = first_scene.title.lower()

            if first_scene.duration <= 6.0:
                hook_score += 15.0
            elif first_scene.duration <= 8.0:
                hook_score += 5.0
            else:
                warnings.append("Opening hook scene is longer than 8 seconds, increasing drop-off risk.")

            mentions_subject = any(w in first_narration or w in first_title for w in topic_words_sig)
            if mentions_subject or not topic_words_sig:
                hook_score += 20.0
            else:
                warnings.append("Opening hook does not explicitly mention or establish the subject.")
                hook_score = max(20.0, hook_score - 20.0)

            has_tension = any(w in first_narration for w in [
                "problem", "drain", "bottleneck", "cost", "break", "struggle", "fatigue",
                "risk", "flaw", "why", "how", "challenge", "limit", "fail", "slow"
            ])
            if has_tension:
                hook_score += 15.0

            has_generic_hook = any(re.search(pat, first_narration, re.IGNORECASE) for pat in cls.GENERIC_HOOK_PATTERNS)
            if has_generic_hook:
                hook_score = max(15.0, hook_score - 35.0)
                warnings.append("Opening hook contains generic template filler ('Here is how you actually master', 'zero fluff', etc.). Replace with subject-specific tension.")
        else:
            hook_score = 0.0

        hook_score = min(100.0, max(0.0, hook_score))

        # ---------------------------------------------------------
        # 4. Factual Reliability: audit every asserted text against evidence
        # ---------------------------------------------------------
        all_narrations = " ".join(sc.narration for sc in scenes)
        unsupported_claims_found: List[Dict[str, Any]] = []
        material_claims: List[Dict[str, Any]] = []
        unverified_statements: List[Dict[str, Any]] = []
        severity_penalties = 0.0
        penalised = set()
        cta_text_norm = ((brief.call_to_action if brief else plan.script.cta) or "").strip().lower().rstrip(".!")

        for unit in cls._text_units(plan):
            text = unit["text"]
            is_cta = "script.cta" in unit["locations"] or (cta_text_norm and text.strip().lower().rstrip(".!") == cta_text_norm)
            a = ClaimAuditor.assess(text, brief, is_cta=bool(is_cta))
            if not a.is_material:
                if "narration" in unit["kinds"] or "script" in unit["kinds"]:
                    c = ClaimAuditor.classify_sentence(text, brief, is_cta=bool(is_cta))
                    if c.verification_status == "unverified" and c.warning_notes and \
                            c.claim_category in ("general_statement", "technical_explanation", "conceptual_explanation"):
                        unverified_statements.append({"text": text, "category": c.claim_category,
                                                      "locations": unit["locations"]})
                continue
            supported = a.is_supported
            entry = {
                "text": text,
                "locations": unit["locations"],
                "supported": supported,
                "category": a.primary_category.value,
                "supporting_reference": a.support.reference if supported and a.support else None,
                "supporting_evidence": a.support.text if supported and a.support else None,
                "detections": [{"kind": d.kind, "category": d.category.value, "text": d.matched} for d in a.detections],
            }
            material_claims.append(entry)
            if supported:
                continue

            kinds = unit["kinds"]
            where = "Narration" if "narration" in kinds else ("On-screen text" if "on_screen" in kinds else "Script")
            for d in a.unsupported:
                key = (d.kind, d.matched.lower())
                if key in penalised:
                    continue
                penalised.add(key)
                cat = d.category.value
                unsupported_claims_found.append({"category": cat, "kind": d.kind, "text": d.matched,
                                                 "claim": text, "locations": unit["locations"]})
                if d.kind == "risk" and cat in cls.HIGH_RISK:
                    penalty = 30.0
                    msg = f"{where} contains unsupported absolute claims or unverified metrics ('{d.matched}'). Use cautious, realistic phrasing."
                elif d.kind == "risk":
                    penalty = 20.0
                    msg = f"{where} contains unverified measurable metrics ('{d.matched}') not supported by the brief."
                elif d.kind == "product_integration":
                    penalty = 20.0
                    msg = f"{where} introduces third-party integration ('{d.matched.title()}') not specified in the brief."
                elif d.kind == "superiority":
                    penalty = 20.0
                    msg = f"{where} makes an unsupported superiority or comparison claim ('{d.matched}')."
                elif d.kind == "popularity":
                    penalty = 20.0
                    msg = f"{where} makes an unsupported popularity or preference claim ('{d.matched}')."
                elif d.kind == "audience_generalization":
                    penalty = 15.0
                    msg = f"{where} makes an unsupported audience-wide generalisation ('{d.matched}')."
                elif d.kind == "statistic":
                    penalty = 20.0
                    msg = f"{where} cites an unsupported statistic or quantity ('{d.matched}')."
                elif d.kind == "established_fact":
                    penalty = 20.0
                    msg = f"{where} presents an unsupported assertion as established fact ('{d.matched}')."
                elif d.kind == "absolute":
                    penalty = 20.0
                    msg = f"{where} makes an unqualified absolute assertion ('{d.matched}') with no supporting evidence."
                elif d.kind == "disallowed":
                    penalty = 30.0
                    msg = f"{where} contains a claim the brief explicitly disallows ('{d.matched}')."
                else:
                    penalty = 20.0
                    msg = f"Unsupported product capability in {where.lower()}: '{text}' is not established by the brief's features, prompt or verified claims."
                severity_penalties += penalty
                if msg not in warnings:
                    warnings.append(msg)

        has_unsupported_legacy = bool(unsupported_claims_found)
        if unverified_statements:
            # Explanatory statements are not blocking, but they are not facts either.
            warnings.append(
                f"{len(unverified_statements)} general or technical statement(s) are unverified: no supplied "
                "evidence backs them. They are presented as explanation; qualify them or supply evidence if they "
                "are meant as facts."
            )

        # Structured claim records must match their actual evidence
        provenance_issues = cls._audit_structured_claims(plan, brief)
        for issue in provenance_issues:
            severity_penalties += 10.0
            msg = f"Claim provenance issue ({issue['kind']}): {issue['message']}"
            if msg not in warnings:
                warnings.append(msg)

        factual_reliability_score = max(10.0, 100.0 - severity_penalties)

        # ---------------------------------------------------------
        # 5. Evidence Coverage: supported material claims / material claims
        # ---------------------------------------------------------
        supported_material = sum(1 for m in material_claims if m["supported"])
        evidence_coverage_applicable = len(material_claims) > 0
        if evidence_coverage_applicable:
            evidence_coverage_score = round(100.0 * supported_material / len(material_claims), 1)
        else:
            evidence_coverage_score = 100.0
        if evidence_coverage_applicable and evidence_coverage_score < 100.0:
            recommendations.append("Back every material claim with an explicit feature, prompt statement or verified claim, or remove it.")

        # ---------------------------------------------------------
        # 6. Narrative Coherence (0 - 100)
        # ---------------------------------------------------------
        coherence_score = 60.0
        beats_present = [sc.narrative_beat for sc in scenes if sc.narrative_beat]
        has_hook_beat = any("hook" in b for b in beats_present[:1])
        has_cta_beat = any("cta" in b or "action" in b for b in beats_present[-1:])
        if has_hook_beat:
            coherence_score += 10.0
        if has_cta_beat:
            coherence_score += 10.0
        if len(scenes) >= 3:
            coherence_score += 10.0

        subject_mentions = sum(1 for sc in scenes if any(w in sc.narration.lower() for w in topic_words_sig))
        if subject_mentions >= 2 or not topic_words_sig:
            coherence_score += 10.0
        else:
            warnings.append("Narration lacks subject-specific terminology across scenes.")
            coherence_score = max(20.0, coherence_score - 20.0)

        # PENALTY: Unsupported claims / hyperbole penalizes coherence
        if unsupported_claims_found or has_unsupported_legacy:
            coherence_score = max(15.0, coherence_score - 25.0)

        # PENALTY: Generic filler narration
        has_generic_filler = any(re.search(pat, all_narrations, re.IGNORECASE) for pat in cls.GENERIC_FILLER_PATTERNS)
        if has_generic_filler:
            coherence_score = max(15.0, coherence_score - 25.0)
            warnings.append("Scene narration contains generic filler text.")

        coherence_score = min(100.0, max(0.0, coherence_score))

        # ---------------------------------------------------------
        # 7. Scene Progression (0 - 100)
        # ---------------------------------------------------------
        progression_score = 65.0
        titles = [sc.title.strip().lower() for sc in scenes if sc.title]
        unique_titles = set(titles)

        if len(titles) > len(unique_titles):
            dup_count = len(titles) - len(unique_titles)
            progression_score = max(15.0, progression_score - (dup_count * 25.0))
            warnings.append("Duplicate scene titles detected across scenes.")
        else:
            progression_score += 15.0

        has_repeated_narration = False
        for i in range(len(scenes) - 1):
            words_a = set(re.findall(r"\b\w+\b", scenes[i].narration.lower()))
            words_b = set(re.findall(r"\b\w+\b", scenes[i+1].narration.lower()))
            if words_a and words_b:
                overlap = len(words_a & words_b) / len(words_a | words_b)
                if overlap > 0.60:
                    has_repeated_narration = True
                    break

        if has_repeated_narration:
            progression_score = max(15.0, progression_score - 30.0)
            warnings.append("Repeated scene narration detected across scenes.")
        else:
            progression_score += 15.0

        if len(scenes) >= 3 and has_hook_beat and has_cta_beat:
            progression_score += 5.0

        progression_score = min(100.0, max(0.0, progression_score))

        # ---------------------------------------------------------
        # 8. Metaphor Quality (0 - 100)
        # ---------------------------------------------------------
        metaphor_score = 55.0
        metaphor_objects = []
        for sc in scenes:
            m_obj = None
            if sc.metaphor_detail:
                if isinstance(sc.metaphor_detail, dict):
                    m_obj = sc.metaphor_detail.get("visual_object")
                else:
                    m_obj = getattr(sc.metaphor_detail, "visual_object", None)
            if not m_obj and sc.metaphor and sc.metaphor != "none":
                m_obj = sc.metaphor
            if m_obj:
                metaphor_objects.append(m_obj)

        unique_metaphors = set(metaphor_objects)
        metaphor_ratio = len(metaphor_objects) / max(1, total_scenes)

        if metaphor_ratio >= 0.8:
            metaphor_score += 25.0
        elif metaphor_ratio < 0.6:
            warnings.append("Some scenes lack concrete visual metaphors, risking visual fatigue.")
            recommendations.append("Assign distinct physical visual objects to every scene.")

        if total_scenes >= 3:
            if len(unique_metaphors) <= 1:
                metaphor_score = max(15.0, metaphor_score - 40.0)
                warnings.append("Severe metaphor repetition: multiple scenes reuse the identical visual object. Each scene should feature a distinct physical visual metaphor.")
            elif len(unique_metaphors) < total_scenes * 0.7:
                metaphor_score = max(25.0, metaphor_score - 20.0)
                warnings.append("Some visual metaphors are repeated across scenes.")
            else:
                metaphor_score += 15.0

        metaphor_score = min(100.0, max(0.0, metaphor_score))

        # ---------------------------------------------------------
        # 9. Visual Relevance (0 - 100)
        # ---------------------------------------------------------
        visual_score = 75.0
        has_objects = all(len(sc.objects) > 0 for sc in scenes)
        has_lighting = all(sc.lighting is not None for sc in scenes)
        has_camera = all(sc.camera is not None for sc in scenes)
        if has_objects:
            visual_score += 10.0
        if has_lighting:
            visual_score += 10.0
        if has_camera:
            visual_score += 5.0
        visual_score = min(100.0, max(0.0, visual_score))

        # ---------------------------------------------------------
        # 10. Brand Consistency (0 - 100)
        # ---------------------------------------------------------
        brand_score = 85.0
        if brief and getattr(brief, "brand_identity", None):
            brand_primary = brief.brand_identity.primary_color
            brand_used = any(
                (sc.lighting and sc.lighting.key_light.lower() == brand_primary.lower()) or
                any(t.color_hex.lower() == brand_primary.lower() for t in sc.typography) or
                any(o.color_hex and o.color_hex.lower() == brand_primary.lower() for o in sc.objects)
                for sc in scenes
            )
            if brand_used:
                brand_score = 95.0
            else:
                brand_score = 50.0
                warnings.append(f"Brand identity color ({brand_primary}) was supplied but not utilized in scene lighting or typography.")
                recommendations.append(f"Ensure brand primary color ({brand_primary}) is applied to key lights or typography highlights.")
        elif brief and getattr(brief, "reference_dna", None):
            brand_score = 95.0

        # ---------------------------------------------------------
        # 11. CTA Relevance (0 - 100)
        # ---------------------------------------------------------
        cta_score = 60.0
        if total_scenes > 0:
            last_scene = scenes[-1]
            last_narration = last_scene.narration.lower()
            last_title = last_scene.title.lower()

            desired_cta = (brief.call_to_action if brief else plan.script.cta) or ""
            desired_cta_words = {w.lower() for w in re.findall(r"\b\w+\b", desired_cta) if len(w) > 3}

            if desired_cta_words:
                matched_words = [w for w in desired_cta_words if w in last_narration or w in last_title]
                if matched_words:
                    cta_score = 95.0
                else:
                    cta_score = 35.0
                    warnings.append(f"Final scene narration does not communicate the user's requested call-to-action ('{desired_cta}').")
                    recommendations.append("Align the last scene's script directly with the requested call to action.")
            else:
                if any(w in last_narration for w in ["start", "order", "save", "try", "join", "visit", "explore", "follow"]):
                    cta_score = 90.0
                else:
                    cta_score = 70.0

        cta_score = min(100.0, max(0.0, cta_score))

        # ---------------------------------------------------------
        # Composite Weighted Creative Score vs Factual Reliability
        # ---------------------------------------------------------
        creative_weights = {
            "narrative_coherence": 0.15,
            "hook_strength": 0.15,
            "scene_progression": 0.10,
            "visual_relevance": 0.15,
            "metaphor_quality": 0.15,
            "brand_consistency": 0.10,
            "timing_accuracy": 0.10,
            "cta_relevance": 0.10
        }

        scores_dict = {
            "narrative_coherence": round(coherence_score, 1),
            "hook_strength": round(hook_score, 1),
            "scene_progression": round(progression_score, 1),
            "visual_relevance": round(visual_score, 1),
            "metaphor_quality": round(metaphor_score, 1),
            "brand_consistency": round(brand_score, 1),
            "timing_accuracy": round(timing_score, 1),
            "cta_relevance": round(cta_score, 1),
            "factual_reliability": round(factual_reliability_score, 1),
            "evidence_coverage": round(evidence_coverage_score, 1)
        }

        creative_quality = round(sum(scores_dict[k] * creative_weights[k] for k in creative_weights), 1)

        # Factual reliability acts as a decisive veto / constraint on overall score
        if factual_reliability_score < 50.0:
            overall_score = min(round(creative_quality * 0.5, 1), round(factual_reliability_score, 1))
        elif factual_reliability_score < 70.0:
            overall_score = min(round(creative_quality * 0.75, 1), round(factual_reliability_score + 10.0, 1))
        elif factual_reliability_score < 95.0:
            overall_score = round(0.75 * creative_quality + 0.25 * factual_reliability_score, 1)
        else:
            overall_score = creative_quality

        critical_warnings = [
            w for w in warnings
            if any(term in w.lower() for term in [
                "generic template filler", "unsupported absolute claims", "unverified metrics",
                "severe metaphor repetition", "does not communicate the user's requested call-to-action",
                "duplicate scene titles", "repeated scene narration"
            ])
        ]
        factual_blocking = bool(unsupported_claims_found) or bool(provenance_issues)
        passed = (
            (overall_score >= 70.0) and
            (factual_reliability_score >= 60.0) and
            (not factual_blocking) and
            (len(critical_warnings) == 0) and
            (duration_delta <= 1.0)
        )

        return PlanQualityScore(
            overall_score=overall_score,
            passed=passed,
            structural_validity=structural_valid,
            creative_quality_score=creative_quality,
            factual_reliability_score=round(factual_reliability_score, 1),
            evidence_coverage_score=round(evidence_coverage_score, 1),
            scores=scores_dict,
            speaking_rate_wpm=round(overall_wpm, 1),
            total_duration_seconds=round(total_dur, 2),
            target_duration_seconds=round(target_dur, 2),
            duration_delta_seconds=round(duration_delta, 2),
            warnings=warnings,
            recommendations=recommendations,
            details={
                "scene_count": total_scenes,
                "total_words": total_words,
                "average_scene_duration": round(total_dur / max(1, total_scenes), 2),
                "scene_wpms": [round(w, 1) for w in scene_wpms],
                "unsupported_claims_count": len(unsupported_claims_found),
                "unsupported_claims": unsupported_claims_found,
                "material_claims": material_claims,
                "material_claim_count": len(material_claims),
                "unverified_statements": unverified_statements,
                "supported_material_claim_count": supported_material,
                "evidence_coverage_applicable": evidence_coverage_applicable,
                "provenance_issues": provenance_issues,
                "factual_blocking": factual_blocking,
                "score_dimensions": {
                    "structural_validity": {"valid": structural_valid, "errors": structural_errors},
                    "creative_quality": creative_quality,
                    "factual_reliability": round(factual_reliability_score, 1),
                    "evidence_coverage": round(evidence_coverage_score, 1),
                },
                "critical_defect_count": len(critical_warnings)
            }
        )
