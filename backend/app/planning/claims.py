"""
Claim auditing shared by the deterministic provider and the plan validator (Task 03.2.1).

Principles
- Evidence is only what the user supplied: verified claims, explicit features,
  prompt sentences and (for call-to-action text only) the CTA. ``brief.topic`` is
  a name, never evidence that the subject has any capability.
- Support is phrase-level: an evidence phrase must be restated in the claim, and
  the claim may not add material content beyond the evidence it restates.
  Sharing individual words with the brief is not support.
- Classification follows the sentence text. A scene's narrative role never makes
  factual text hypothetical, and inferred text is never marked user-supplied.
"""
import re
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Sequence, Tuple

from ..schemas.claims import (
    ClaimCategory, ClaimMetadata, ClaimSourceType, ClaimVerificationStatus,
)

# ---------------------------------------------------------------------------
# Lexical helpers
# ---------------------------------------------------------------------------
STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "of", "to", "in", "on", "for", "with", "by", "at", "as",
    "is", "are", "was", "were", "be", "been", "being", "it", "its", "this", "that", "these", "those",
    "your", "you", "our", "we", "us", "their", "they", "them", "from", "into", "so", "than", "then",
    "can", "will", "just", "very", "more", "most", "all", "any", "each", "every", "also", "has", "have",
    "had", "do", "does", "did", "who", "what", "which", "when", "where", "how", "why", "not", "no",
}

# Connective verbs that attach a supplied feature to the subject without adding
# a capability of their own ("It comes with X", "It also offers Y").
NEUTRAL_CONNECTIVES = {
    "come", "comes", "offer", "offers", "include", "includes", "feature", "features", "provide",
    "provides", "support", "supports", "handle", "handles", "connect", "connects", "through",
    "built", "made", "designed", "here", "meet", "introducing", "help", "helps", "let", "lets",
    "use", "uses", "using", "via", "available", "get", "gets", "now",
}


def _stem(word: str) -> str:
    w = word.lower()
    for suf in ("ically", "ations", "ation", "ments", "ment", "ings", "ing", "edly", "ed", "ies", "es", "ly", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            if suf == "ies":
                return w[: -3] + "y"
            return w[: -len(suf)]
    return w


def tokens(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def content_tokens(text: str, drop: Iterable[str] = ()) -> List[str]:
    dropped = set(drop)
    return [_stem(t) for t in tokens(text) if t not in STOPWORDS and t not in dropped]


def _strip_phrase(text: str, phrase: Optional[str]) -> str:
    if not phrase:
        return text
    return re.sub(re.escape(phrase), " ", text, flags=re.IGNORECASE)


def _contains_sequence(haystack: Sequence[str], needle: Sequence[str]) -> bool:
    if not needle or len(needle) > len(haystack):
        return False
    n = len(needle)
    return any(list(haystack[i:i + n]) == list(needle) for i in range(len(haystack) - n + 1))


def split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]


# ---------------------------------------------------------------------------
# Material claim detection
# ---------------------------------------------------------------------------
RISK_PATTERNS = {
    ClaimCategory.FINANCIAL_OUTCOME: [
        r"\bguarantee[sd]?\b", r"\b100\s*%", r"\brisk-?free\b", r"\bdoubles?\s+(your\s+)?returns?\b",
        r"\bsaves?\s+\d+[\d.]*\s*%", r"\b\d+x\s+(roi|returns?|profit)\b", r"\bget\s+rich\b",
        r"\bexponential\s+gains?\b", r"\bunbeatable\s+yield\b", r"\bzero\s+(error|downtime|defect|risk|bugs?|failures?)s?\b",
        r"\beliminates?\s+(all|100%)\b", r"\bnever\s+fails?\b", r"\binfallible\b", r"\bfoolproof\b",
        r"\balways\s+succeeds?\b", r"\b(rates?\s+)?drops?\s+to\s+zero\b",
    ],
    ClaimCategory.PERFORMANCE_METRIC: [
        r"\b\d+(\.\d+)?x\b", r"\bmultipl(y|ies)\b", r"\binstant(aneous)?\s+latency\b", r"\bsub-millisecond\b",
        r"\bzero\s+latency\b", r"\binfinite(ly)?\s+scal\w*\b", r"\b\d+[\d.]*\s*%\s*(faster|less|more|fewer|uptime|accuracy)\b",
        r"\btwice\s+as\b", r"\b(half|double)\s+the\s+time\b",
    ],
    ClaimCategory.SECURITY_COMPLIANCE: [
        r"\bunhackable\b", r"\b100\s*%\s*secure\b", r"\bzero\s+breach(es)?\b", r"\bbulletproof\b", r"\bimpenetrable\b",
        r"\bsoc\s*2\b", r"\bhipaa\b", r"\biso\s*27001\b", r"\bgdpr\b", r"\bpci[- ]?dss\b",
        r"\bend-to-end\s+encrypt\w*\b", r"\bbank-grade\b", r"\bmilitary-grade\b", r"\bcertified\b", r"\bcompliant\b",
    ],
    ClaimCategory.CUSTOMER_EVIDENCE: [
        r"\b\d[\d,]*\+?\s*(users|customers|teams|enterprises|companies|developers|downloads|freelancers|clients)\b",
        r"\b\d+\s*%\s*(of\s+\w+|satisfaction)\b", r"\brated\s+#?1\b", r"\b#1\b", r"\bworld'?s\s+(#?1|best|leading)\b",
        r"\btrusted\s+by\b", r"\baward-winning\b", r"\bindustry-leading\b",
    ],
    ClaimCategory.MEDICAL_LEGAL: [
        r"\bcures?\b", r"\bprevents?\s+(disease|carpal\s+tunnel|injur\w+|chronic\s+pain)\b", r"\bfda\b",
        r"\bclinically\s+(proven|tested)\b", r"\blegally\s+binding\b", r"\bheals?\b",
    ],
}

INTEGRATION_NAMES = [
    "stripe", "paypal", "square", "quickbooks", "xero", "salesforce", "hubspot", "plaid", "shopify",
    "slack", "zapier", "jira", "notion", "github", "gitlab", "aws", "azure", "gcp", "google cloud",
    "kubernetes", "terraform", "twilio", "apple pay", "google pay", "venmo", "wise", "openai",
]
INTEGRATION_VERBS = r"\b(integrat\w*|sync\w*|connects?\s+(to|with)|plugs?\s+into|works\s+with)\b"

CAPABILITY_TERMS = [
    r"\bautomat\w*\b", r"\bauto-\w+\b", r"\bai-powered\b", r"\bone-click\b", r"\bwebhooks?\b",
    r"\breconcil\w*\b", r"\breceipts?\b", r"\btax[- ](filing|compliant|compliance|forms?)\b", r"\breal-time\b",
    r"\bdashboards?\b", r"\banalytics\b", r"\balerts?\b", r"\bnotifications?\b", r"\bbookkeeping\b",
    r"\binvoice\s+(tracking|generation|automation|reminders?)\b", r"\bpayment\s+(requests?|reminders?|links?|integrations?)\b",
    r"\bcentrali[sz]ed\b", r"\bunified\s+(workspace|platform|dashboard)\b", r"\bencrypt\w*\b",
    r"\bbackups?\b", r"\boffline\s+mode\b", r"\bsso\b", r"\bmulti-factor\b", r"\b2fa\b",
]
CAPABILITY_VERBS = (
    r"\b(automates?|handles?|sends?|generates?|tracks?|syncs?|reconciles?|issues?|provides?|offers?|"
    r"includes?|comes\s+with|features?|supports?|lets\s+you|enables?|manages?|organi[sz]es?|monitors?|"
    r"detects?|encrypts?|prevents?|protects?|schedules?|analy[sz]es?|optimi[sz]es?|delivers?|files?|"
    r"calculates?|predicts?|consolidates?|connects?|integrates?|processes?|stores?|backs\s+up|accepts?)\b"
)
SELF_REFERENCE = r"^(it|our\s+\w+|we|this\s+(app|tool|platform|product|device|service))\b"

HYPOTHETICAL_FRAMES = r"^(imagine|picture|suppose|what\s+if|for\s+example|for\s+instance|say\s+you|let'?s\s+say|hypothetically)\b"
FIGURATIVE_MARKERS = r"\b(is\s+like|like\s+a|like\s+an|as\s+if|think\s+of\s+it\s+as|acts\s+as\s+a)\b"

PRODUCT_NOUNS = r"\b(app|application|tool|platform|product|device|service|software|hardware|keyboard|camera|engine|suite|solution|system|brand|network|api|sdk)\b"


@dataclass
class Detection:
    kind: str                 # risk | product_integration | product_capability | disallowed
    category: ClaimCategory
    matched: str


@dataclass
class Evidence:
    kind: str                 # verified | explicit_feature | prompt | cta
    reference: str
    text: str


@dataclass
class ClaimAssessment:
    text: str
    detections: List[Detection] = field(default_factory=list)
    supports: List[Evidence] = field(default_factory=list)
    unsupported: List[Detection] = field(default_factory=list)
    unexplained_tokens: List[str] = field(default_factory=list)
    refers_to_subject: bool = False
    is_cta: bool = False

    @property
    def support(self) -> Optional[Evidence]:
        return self.supports[0] if self.supports else None

    @property
    def is_material(self) -> bool:
        if self.detections:
            return True
        # Restating supplied product facts about the subject is a material claim too.
        return bool(self.refers_to_subject and any(e.kind != "cta" for e in self.supports))

    @property
    def is_supported(self) -> bool:
        return bool(self.supports) and not self.unsupported

    @property
    def primary_category(self) -> ClaimCategory:
        order = [ClaimCategory.SECURITY_COMPLIANCE, ClaimCategory.FINANCIAL_OUTCOME, ClaimCategory.MEDICAL_LEGAL,
                 ClaimCategory.CUSTOMER_EVIDENCE, ClaimCategory.PERFORMANCE_METRIC,
                 ClaimCategory.PRODUCT_INTEGRATION, ClaimCategory.PRODUCT_FEATURE]
        cats = {d.category for d in self.detections}
        for c in order:
            if c in cats:
                return c
        return ClaimCategory.PRODUCT_FEATURE


class ClaimAuditor:
    # ------------------------------------------------------------------
    # Evidence
    # ------------------------------------------------------------------
    @staticmethod
    def evidence_items(brief) -> List[Evidence]:
        if brief is None:
            return []
        items: List[Evidence] = []
        for i, c in enumerate(getattr(brief, "verified_claims", []) or []):
            if c and c.strip():
                items.append(Evidence("verified", f"brief.verified_claims[{i}]", c.strip()))
        for i, f in enumerate(getattr(brief, "explicit_features", []) or []):
            if f and f.strip():
                items.append(Evidence("explicit_feature", f"brief.explicit_features[{i}]", f.strip()))
        for s in split_sentences(getattr(brief, "prompt", None) or ""):
            s = s.rstrip(".!?").strip()
            if s:
                items.append(Evidence("prompt", "brief.prompt", s))
        cta = getattr(brief, "call_to_action", None)
        if cta and cta.strip():
            items.append(Evidence("cta", "brief.call_to_action", cta.strip().rstrip(".!")))
        return items

    @staticmethod
    def _topic(brief) -> str:
        return (getattr(brief, "topic", "") or "").strip() if brief is not None else ""

    @classmethod
    def refers_to_subject(cls, text: str, brief) -> bool:
        topic = cls._topic(brief)
        low = text.lower().strip()
        if topic and topic.lower() in low:
            return True
        return bool(re.search(SELF_REFERENCE, low))

    # ------------------------------------------------------------------
    # Detection
    # ------------------------------------------------------------------
    @classmethod
    def detect(cls, text: str, brief=None) -> List[Detection]:
        low = text.lower()
        found: List[Detection] = []
        seen = set()
        for cat, pats in RISK_PATTERNS.items():
            for pat in pats:
                for m in re.finditer(pat, low):
                    key = (cat, m.group(0))
                    if key not in seen:
                        seen.add(key)
                        found.append(Detection("risk", cat, m.group(0)))
        for name in INTEGRATION_NAMES:
            if re.search(r"\b" + re.escape(name) + r"\b", low):
                found.append(Detection("product_integration", ClaimCategory.PRODUCT_INTEGRATION, name))
        if not any(d.kind == "product_integration" for d in found) and re.search(INTEGRATION_VERBS, low):
            m = re.search(INTEGRATION_VERBS, low)
            found.append(Detection("product_integration", ClaimCategory.PRODUCT_INTEGRATION, m.group(0)))
        cap = None
        for pat in CAPABILITY_TERMS:
            m = re.search(pat, low)
            if m:
                cap = m.group(0)
                break
        if cap is None and cls.refers_to_subject(text, brief):
            stripped = _strip_phrase(low, cls._topic(brief).lower() or None)
            m = re.search(CAPABILITY_VERBS, stripped)
            if m:
                cap = m.group(0)
        if cap is not None:
            found.append(Detection("product_capability", ClaimCategory.PRODUCT_FEATURE, cap))
        for i, d in enumerate(getattr(brief, "disallowed_claims", []) or [] if brief is not None else []):
            d_c = content_tokens(d)
            if d_c and _contains_sequence(content_tokens(text), d_c):
                found.append(Detection("disallowed", ClaimCategory.GENERAL_STATEMENT, d))
        return found

    # ------------------------------------------------------------------
    # Support (phrase-level)
    # ------------------------------------------------------------------
    @classmethod
    def assess(cls, text: str, brief, is_cta: bool = False) -> ClaimAssessment:
        a = ClaimAssessment(text=text, is_cta=is_cta)
        a.detections = cls.detect(text, brief)
        a.refers_to_subject = cls.refers_to_subject(text, brief)
        if brief is None:
            a.unsupported = list(a.detections)
            return a

        topic = cls._topic(brief)
        claim_seq = content_tokens(_strip_phrase(text, topic))
        evidence = cls.evidence_items(brief)

        matched: List[Evidence] = []
        for ev in evidence:
            if ev.kind == "cta" and not is_cta and not cls._looks_like_cta(text, ev):
                continue
            ev_seq = content_tokens(_strip_phrase(ev.text, topic))
            if ev_seq and _contains_sequence(claim_seq, ev_seq):
                matched.append(ev)
        order = {"verified": 0, "explicit_feature": 1, "prompt": 2, "cta": 3}
        matched.sort(key=lambda e: order[e.kind])

        covered = set()
        for ev in matched:
            covered.update(content_tokens(_strip_phrase(ev.text, topic)))
        connectives = {_stem(w) for w in NEUTRAL_CONNECTIVES}
        audience = set(content_tokens(getattr(brief, "target_audience", "") or ""))
        leftover = [t for t in claim_seq if t not in covered and t not in connectives and t not in audience]
        a.unexplained_tokens = leftover
        a.supports = matched

        # The user's own call-to-action, restated, is an instruction to the viewer,
        # not a product claim: words it contains (e.g. "Star on GitHub") are not
        # treated as capability or integration claims.
        cta_ev = next((e for e in matched if e.kind == "cta"), None)
        if cta_ev is not None:
            cta_tokens = set(content_tokens(cta_ev.text))
            a.detections = [d for d in a.detections
                            if d.kind == "disallowed" or not (set(content_tokens(d.matched)) <= cta_tokens)]

        # A detection is supported only when the evidence that restates it also
        # contains the detected phrase, and the claim adds nothing beyond evidence.
        for d in a.detections:
            if d.kind == "disallowed":
                a.unsupported.append(d)
                continue
            d_tokens = set(content_tokens(d.matched)) - connectives
            ok = False
            for ev in matched:
                if ev.kind == "cta" and d.kind != "risk":
                    continue
                ev_tokens = set(content_tokens(_strip_phrase(ev.text, topic)))
                if d_tokens <= ev_tokens or (not d_tokens and ev.kind in ("explicit_feature", "verified")):
                    ok = True
                    break
            if ok and leftover:
                # Extra content beyond the evidence makes the restatement indefensible
                # only when the extra content itself carries the material assertion.
                extra_text = " ".join(leftover)
                if cls.detect(extra_text, None) or set(leftover) & d_tokens:
                    ok = False
            if not ok:
                a.unsupported.append(d)

        # Material product statements with supporting evidence but unexplained
        # material additions ("It is a payments app that files your taxes").
        return a

    @staticmethod
    def _looks_like_cta(text: str, ev: Evidence) -> bool:
        ev_c = content_tokens(ev.text)
        return bool(ev_c) and _contains_sequence(content_tokens(text), ev_c)

    # ------------------------------------------------------------------
    # Classification -> ClaimMetadata
    # ------------------------------------------------------------------
    @classmethod
    def classify_sentence(
        cls, text: str, brief, origin: Optional[str] = None, location: Optional[str] = None,
        is_cta: bool = False,
    ) -> ClaimMetadata:
        """
        ``origin`` is a hint about how the text was produced (e.g. 'metaphor',
        'generated_concept', 'hypothetical'). It never overrides what the text says.
        """
        text = text.strip()
        low = text.lower()
        a = cls.assess(text, brief, is_cta=is_cta)

        def meta(cat, src, status, ref=None, ev=None, conf=1.0, note=None) -> ClaimMetadata:
            return ClaimMetadata(
                claim_text=text, claim_category=cat, source_type=src, verification_status=status,
                supporting_reference=ref, supporting_evidence=ev, location=location, confidence=conf,
                warning_notes=note,
            )

        if a.is_material:
            if a.is_supported:
                ev = a.support
                verified = ev.kind == "verified"
                return meta(
                    a.primary_category,
                    ClaimSourceType.VERIFIED_EVIDENCE if verified else ClaimSourceType.USER_BRIEF_EXPLICIT,
                    ClaimVerificationStatus.VERIFIED if verified else ClaimVerificationStatus.USER_SUPPLIED,
                    ref=ev.reference, ev=ev.text,
                )
            missing = ", ".join(sorted({d.matched for d in a.unsupported})) or "claim"
            return meta(
                a.primary_category, ClaimSourceType.UNVERIFIED_ASSUMPTION,
                ClaimVerificationStatus.FLAGGED_UNSUPPORTED, conf=0.3,
                note=f"No user-supplied evidence establishes: {missing}",
            )

        if re.search(HYPOTHETICAL_FRAMES, low):
            return meta(ClaimCategory.HYPOTHETICAL_EXAMPLE, ClaimSourceType.HYPOTHETICAL_EXAMPLE,
                        ClaimVerificationStatus.CREATIVE_LICENSE, ref="creative_license:hypothetical_framing", conf=0.9)

        if origin == "metaphor" or re.search(FIGURATIVE_MARKERS, low):
            return meta(ClaimCategory.CREATIVE_METAPHOR, ClaimSourceType.CREATIVE_INTERPRETATION,
                        ClaimVerificationStatus.CREATIVE_LICENSE, ref="creative_license:metaphor", conf=0.95)

        cta_ev = next((e for e in a.supports if e.kind == "cta"), None)
        if cta_ev is not None:
            return meta(ClaimCategory.CALL_TO_ACTION, ClaimSourceType.USER_BRIEF_EXPLICIT,
                        ClaimVerificationStatus.USER_SUPPLIED, ref=cta_ev.reference, ev=cta_ev.text)
        if is_cta or origin == "generated_cta":
            return meta(ClaimCategory.CALL_TO_ACTION, ClaimSourceType.USER_BRIEF_INFERRED,
                        ClaimVerificationStatus.UNVERIFIED, conf=0.9)

        if origin == "generated_concept":
            return meta(ClaimCategory.CONCEPTUAL_EXPLANATION, ClaimSourceType.USER_BRIEF_INFERRED,
                        ClaimVerificationStatus.UNVERIFIED, conf=0.85,
                        note="General explanation of the subject area; not a claim about a specific product.")

        return meta(ClaimCategory.GENERAL_STATEMENT, ClaimSourceType.USER_BRIEF_INFERRED,
                    ClaimVerificationStatus.UNVERIFIED, conf=0.85)

    @classmethod
    def classify_text(cls, text: str, brief, origin: Optional[str] = None, location: Optional[str] = None,
                      is_cta: bool = False) -> List[ClaimMetadata]:
        return [cls.classify_sentence(s, brief, origin=origin, location=location, is_cta=is_cta)
                for s in split_sentences(text)]

    @classmethod
    def claims_for_typography(cls, items: Sequence[Tuple[str, str]], brief) -> List[ClaimMetadata]:
        out = []
        for role, txt in items:
            if not txt or not txt.strip():
                continue
            c = cls.classify_sentence(txt, brief, location=f"typography:{role}")
            if c.is_material or c.verification_status == ClaimVerificationStatus.FLAGGED_UNSUPPORTED.value:
                out.append(c)
        return out

    @staticmethod
    def metaphor_claim(visual_object: str, concept: str) -> ClaimMetadata:
        return ClaimMetadata(
            claim_text=f"Visual metaphor: {visual_object} represents {concept}",
            claim_category=ClaimCategory.CREATIVE_METAPHOR,
            source_type=ClaimSourceType.CREATIVE_INTERPRETATION,
            supporting_reference="creative_license:metaphor",
            verification_status=ClaimVerificationStatus.CREATIVE_LICENSE,
            location="visual",
            confidence=1.0,
        )

    # ------------------------------------------------------------------
    # Structured-record checks
    # ------------------------------------------------------------------
    @classmethod
    def find_support(cls, text: str, brief, kinds: Optional[Iterable[str]] = None) -> Optional[Evidence]:
        a = cls.assess(text, brief, is_cta=bool(kinds and "cta" in kinds))
        allowed = set(kinds) if kinds else {"verified", "explicit_feature", "prompt"}
        if a.unsupported:
            return None
        for ev in a.supports:
            if ev.kind in allowed:
                return ev
        return None

    @staticmethod
    def has_hypothetical_framing(text: str) -> bool:
        return bool(re.search(HYPOTHETICAL_FRAMES, (text or "").strip().lower()))
