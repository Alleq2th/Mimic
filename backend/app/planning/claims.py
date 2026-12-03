"""
Claim auditing shared by the deterministic provider and the plan validator
(Task 03.2.1, extended in Task 03.2.2).

Task 03.2.2 adds families of assertion signals (superiority and comparison
morphology, popularity, audience-wide quantifiers, statistics and quantities,
established-fact framing, unhedged absolutes) and a generic subject-predicate
check for product sentences. Detection is heuristic: it narrows what can slip
through, it is not complete factual verification.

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


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower()).rstrip(".!?")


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
        r"\bwithin\s+(seconds|minutes|hours|a\s+(day|minute|second))\b", r"\bin\s+(seconds|minutes)\b",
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

# ---------------------------------------------------------------------------
# Task 03.2.2: broader assertion detection
#
# These are families of linguistic signals (comparison morphology, quantifiers
# over people, numeric quantities, evidential framing, absolutes, and a generic
# subject-predicate check for product sentences), not a list of banned phrases.
# They are heuristics: they catch far more wording than the 03.2.1 keyword
# lists, but they are not complete factual verification.
# ---------------------------------------------------------------------------
HEDGES = (
    r"\b(can|could|may|might|often|sometimes|tend\s+to|tends\s+to|typically|usually|frequently|"
    r"many|some|several|perhaps|likely|possibly|potentially|in\s+many\s+cases|it\s+is\s+possible)\b"
)
NEGATION_START = r"^(does\s+not|doesn'?t|do\s+not|don'?t|is\s+not|isn'?t|are\s+not|aren'?t|cannot|can'?t|will\s+not|won'?t|not)\b"

# Words that never form comparatives even though they end in -er / -est.
NOT_COMPARATIVE = {
    "rather", "other", "whether", "either", "neither", "never", "ever", "over", "under", "after", "later",
    "order", "number", "together", "per", "user", "customer", "developer", "power", "matter", "paper",
    "water", "computer", "server", "layer", "player", "member", "partner", "manager", "provider", "consumer",
    "trader", "founder", "designer", "creator", "engineer", "freelancer", "builder", "owner", "buyer", "seller",
}
NOT_SUPERLATIVE = {
    "interest", "request", "test", "honest", "rest", "west", "nest", "guest", "chest", "forest", "harvest",
    "modest", "suggest", "invest", "manifest", "contest", "protest", "latest", "digest", "earnest", "quest",
    "arrest", "priest", "crest", "pest", "vest", "zest", "unrest", "conquest", "inquest", "interest",
}

SUPERIORITY_PATTERNS = [
    r"\b(the|our|its|world'?s|america'?s|europe'?s)\s+best\b(?!\s+practices?)", r"\bbest[- ](in[- ]class|selling|rated|of\s+breed)\b",
    r"\b(market|industry|world|category|sector)[- ]lead\w*", r"\bthe\s+leading\b(?!\s+(cause|reason|driver|source))",
    r"\bleaders?\s+in\b", r"\bleads\s+the\s+(market|industry|pack|way|field)\b", r"\btop[- ](rated|ranked|tier|performing|selling)\b",
    r"\bthe\s+top\b(?!\s+of\b)", r"\boutperform\w*\b", r"\bout(pace|class|shine|sell|run)\w*\b", r"\bsurpass\w*\b",
    r"\bbeats?\s+(every|all|any|the|its|other|rival|competitor)\w*\b", r"\bunlike\s+(other|traditional|legacy|competing|most|any)\b",
    r"\b(no|nothing|nobody)\s+(other|else)\b", r"\bthe\s+only\b", r"\bunmatched\b", r"\bunrival+ed\b", r"\bunparalleled\b",
    r"\bunbeatable\b", r"\bsecond\s+to\s+none\b", r"\bin\s+a\s+(league|class)\s+of\s+its\s+own\b", r"\bworld-class\b",
    r"\bstate-of-the-art\b", r"\bcutting-edge\b", r"\bfirst[- ](ever|of\s+its\s+kind)\b", r"\b(number|no\.?)\s*(one|1)\b", r"(?<!\w)#\s?1\b",
    r"\b(the|our|its)\s+(most|least)\s+(?!important\b|obvious\b|interesting\b)\w+",
]
POPULARITY_PATTERNS = [
    r"\bloved\s+by\b", r"\b(trusted|used|chosen|preferred|relied\s+on|adopted|backed|endorsed|recommended)\s+by\b",
    r"\b(most|wildly|hugely|increasingly|incredibly)\s+popular\b", r"\bpopular\s+(with|among)\b",
    r"\b(everyone|everybody|people|developers|users|creators|customers|teams)'?s?\s+favou?rite\b", r"\bgo-to\b",
    r"\b(everyone|everybody|the\s+world|the\s+internet|the\s+industry)\s+(is|are)\s+(switching|talking|using|loving|moving|adopting)\b",
    r"\bjoin\s+(thousands|millions|hundreds|the\s+\w+\s+who)\b", r"\b(thousands|millions|billions|hundreds)\s+of\b",
    r"\b(widely|broadly|universally)\s+(used|adopted|regarded|recognized|recognised|loved)\b", r"\bindustry[- ]standard\b",
    r"\bbeloved\b", r"\bviral\b", r"\b(fans|customers|users|reviewers|critics)\s+(love|rave|swear|agree|say)\b",
    r"\b(five|5)[- ]star\b", r"\bhighly\s+rated\b", r"\bfastest[- ]growing\b", r"\bbest[- ]selling\b", r"\bsold\s+out\b",
]
PEOPLE_NOUNS = (
    "people|persons|humans|users|customers|clients|buyers|consumers|teams|developers|engineers|designers|"
    "freelancers|founders|startups|businesses|companies|enterprises|organizations|organisations|marketers|"
    "creators|investors|traders|parents|students|professionals|workers|employees|managers|leaders|executives|"
    "experts|beginners|shoppers|patients|athletes|gamers|writers|artists|owners|households|families|americans|"
    "adults|kids|children|men|women|millennials|consumers|programmers|admins|administrators|analysts|researchers"
)
AUDIENCE_QUANTIFIERS = (
    r"\b(every|all|most|nearly\s+all|almost\s+all|nearly\s+every|almost\s+every|virtually\s+all|virtually\s+every|"
    r"the\s+majority\s+of|the\s+vast\s+majority\s+of|none\s+of\s+the|no)\s+(?:\w+\s+){0,2}?(?:{nouns})\b"
)
AUDIENCE_PRONOUNS = r"\b(everyone|everybody|no\s+one|nobody)\b"
STATISTIC_PATTERNS = [
    r"\b\d[\d,.]*\s*(%|percent\b|per\s+cent\b)", r"\b\d+\s+(in|out\s+of)\s+\d+\b",
    r"\b(one|two|three|four|five|six|seven|eight|nine)\s+(in|out\s+of)\s+(two|three|four|five|six|seven|eight|nine|ten|\d+)\b",
    r"\b(half|a\s+third|a\s+quarter|two-thirds|three-quarters|the\s+majority|a\s+minority)\s+of\b", r"\$\s?\d[\d,.]*",
    r"\b\d[\d,.]*\s*(million|billion|trillion|bn|mn)\b", r"\b(millions|billions|trillions)\b",
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|thirty|forty|fifty|hundred|hundreds|thousands)\s+"
    r"(hours|minutes|days|weeks|months|years|percent|times|dollars)\b",
]
NUMBER_LABELS = r"(day|step|part|episode|chapter|season|version|v|phase|level|stage|module|lesson|week|round|section|page|no|#)"
ESTABLISHED_FACT_PATTERNS = [
    r"\b(studies|study|research|science|data|surveys?|experts?|scientists|analysts|reports?|statistics)\s+"
    r"(show|shows|showed|prove|proves|proved|proven|confirm|confirms|suggest|suggests|agree|agrees|say|says|found|finds|indicate|indicates|reveal|reveals)\b",
    r"\b(it\s+is|it'?s)\s+(a\s+)?(proven|known|well-known|established|scientific|documented)\s+(fact|that)\b",
    r"\b(proven|scientifically|statistically|clinically|empirically)\b", r"\baccording\s+to\b",
    r"\bthe\s+(leading|main|primary|biggest|number\s+one|#1|top|single\s+biggest)\s+(cause|reason|driver|source|factor)\b",
    r"\b(everyone|everybody)\s+knows\b", r"\bthe\s+truth\s+is\b", r"\bfacts?\s*:", r"\bundeniabl\w*\b", r"\bit\s+is\s+a\s+fact\b",
]
ABSOLUTE_PATTERNS = [
    r"\b(always|never|every\s+time|without\s+fail|without\s+exception|forever|impossible|inevitabl\w*)\b",
    r"\beliminat\w+\b", r"\b(completely|entirely|totally|fully)\s+(eliminat\w+|remov\w+|solv\w+|prevent\w+|secur\w+|protect\w+|automat\w+)\b",
    r"\bno\s+more\b", r"\bnothing\s+(slips|falls|gets\s+lost|goes\s+wrong)\b", r"\ba\s+thing\s+of\s+the\s+past\b",
]
FIGURATIVE_VEHICLES = (
    r"\b(sea|ocean|mountain|avalanche|storm|flood|maze|labyrinth|jungle|battlefield|symphony|heartbeat|lifeline|"
    r"superpower|north\s+star|secret\s+weapon|rocket\s+fuel|engine\s+room|black\s+hole|tsunami|wildfire|"
    r"drowning|buried|juggling|tightrope|treadmill|puzzle|compass|bridge|blueprint|backbone|spotlight)\b"
)
SUBJECTIVE_WORDS = {
    "simple", "simpler", "simply", "easy", "easier", "easily", "effortless", "effortlessly", "beautiful", "beautifully",
    "elegant", "intuitive", "delightful", "clean", "calm", "calmer", "clear", "clearer", "friendly", "modern", "smart",
    "smarter", "powerful", "fun", "enjoyable", "pleasant", "thoughtful", "thoughtfully", "designed", "crafted", "love",
    "loves", "enjoy", "feel", "feels", "refreshing", "sleek", "polished", "better", "way", "new", "fresh", "bold",
    "brilliant", "gorgeous", "lovely", "inspiring", "joy", "joyful", "peace", "reimagined", "rethought", "care",
    "carefully", "focused", "human", "revolutionary", "game-changing", "exciting", "stylish", "approachable",
    "welcoming", "honest", "transparent", "worth", "deserve", "deserves", "matters", "matter", "good", "great",
    "nice", "wonderful", "amazing", "awesome", "incredible", "fantastic", "remarkable", "light", "lighter",
}
OPINION_MARKERS = (
    r"\b(we\s+believe|we\s+think|we\s+feel|in\s+our\s+(view|opinion)|we\s+hope|you'?ll\s+love|we\s+love|"
    r"our\s+take|i\s+think|i\s+believe|we'?re\s+proud|we\s+made|we\s+built|we\s+designed)\b"
)
NEUTRAL_PHRASES = [r"\bcomes?\s+in\b", r"\bin\s+mind\b", r"\bthat\s+is\s+where\b", r"\bhere\s+is\b", r"\bmeet\b"]
PREDICATE_SKIP = {"also", "now", "quietly", "simply", "finally", "even", "actually", "really", "just", "truly", "still"}
PREDICATE_VERB_STARTS = {
    "is", "are", "was", "were", "has", "have", "can", "will", "would", "could", "makes", "make", "lets", "let",
    "gives", "give", "helps", "help", "keeps", "keep", "turns", "puts", "brings", "takes", "saves", "cuts", "frees",
    "removes", "does", "do", "becomes", "stays", "works", "runs", "means", "knows", "never", "always", "comes",
}
SUBJECT_INTRODUCERS = r"^(with|in|using|through|via|inside|on)\s+$"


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
                 ClaimCategory.CUSTOMER_EVIDENCE, ClaimCategory.COMPETITIVE_COMPARISON,
                 ClaimCategory.PERFORMANCE_METRIC, ClaimCategory.INDUSTRY_STATISTIC,
                 ClaimCategory.PRODUCT_INTEGRATION, ClaimCategory.PRODUCT_FEATURE,
                 ClaimCategory.GENERAL_FACTUAL_ASSERTION]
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
        # The user's own words for the video (quoted voiceover lines, on-screen text,
        # per-scene narration), extracted exactly from the prompt by the interpreter.
        try:
            from ..creative.prompt_interpreter import PromptInterpreter
            interp = PromptInterpreter.interpret(getattr(brief, "topic", "") or "", getattr(brief, "prompt", None) or "")
            own = list(interp.script_lines) + list(interp.on_screen_text) + [interp.title or ""]
            own += [sd.narration for sd in interp.scenes] + [sd.on_screen_text for sd in interp.scenes]
            seen = {e.text.lower() for e in items}
            for line in own:
                for s in split_sentences(line or ""):
                    s = s.rstrip(".!?").strip()
                    if s and s.lower() not in seen:
                        seen.add(s.lower())
                        items.append(Evidence("prompt", "brief.prompt", s))
        except Exception:  # evidence extraction must never break auditing
            pass
        cta = getattr(brief, "call_to_action", None)
        if cta and cta.strip():
            items.append(Evidence("cta", "brief.call_to_action", cta.strip().rstrip(".!")))
        return items

    @staticmethod
    def _topic(brief) -> str:
        return (getattr(brief, "topic", "") or "").strip() if brief is not None else ""

    @staticmethod
    def _brand_short(topic: str) -> Optional[str]:
        """A distinctive short brand name ('PaySync' in 'PaySync Invoicing'), if the first word is one."""
        words = topic.split()
        if len(words) < 2:
            return None
        w = words[0]
        if len(w) > 3 and (re.search(r"[a-z][A-Z]", w) or re.search(r"\d", w)):
            return w
        return None

    @classmethod
    def subject_names(cls, brief) -> List[str]:
        topic = cls._topic(brief)
        names = [topic] if topic else []
        short = cls._brand_short(topic) if topic else None
        if short:
            names.append(short)
        return names

    @classmethod
    def refers_to_subject(cls, text: str, brief) -> bool:
        low = text.lower().strip()
        for name in cls.subject_names(brief):
            if re.search(r"(?<![a-z0-9])" + re.escape(name.lower()) + r"(?![a-z0-9])", low):
                return True
        return bool(re.search(SELF_REFERENCE, low))

    @staticmethod
    def is_product_brief(brief) -> bool:
        """Whether the topic names a product (so sentences about it assert product facts)."""
        if brief is None:
            return False
        if getattr(brief, "explicit_features", None) or getattr(brief, "verified_claims", None):
            return True
        if re.search(PRODUCT_NOUNS, (getattr(brief, "prompt", None) or "").lower()):
            return True
        obj = (getattr(brief, "objective", None) or "").lower()
        return any(w in obj for w in ["commercial", "product", "conversion", "launch", "lead", "sales", "advert"])

    @staticmethod
    def is_hedged(text: str) -> bool:
        return bool(re.search(HEDGES, (text or "").lower()))

    @staticmethod
    def is_figurative(text: str) -> bool:
        low = (text or "").lower()
        return bool(re.search(FIGURATIVE_MARKERS, low) or re.search(FIGURATIVE_VEHICLES, low))

    @staticmethod
    def is_opinion(text: str) -> bool:
        low = (text or "").lower()
        if re.search(OPINION_MARKERS, low):
            return True
        if re.search(r"\b(should|deserves?|ought\s+to)\b", low):
            return True
        words = [w for w in tokens(low) if w not in STOPWORDS]
        subj = sum(1 for w in words if w in SUBJECTIVE_WORDS)
        return bool(words) and subj >= 1 and subj / len(words) >= 0.34

    @staticmethod
    def _audience_nouns(brief) -> str:
        irregular = {"people": "person", "children": "child", "men": "man", "women": "woman"}
        forms = set()
        for n in PEOPLE_NOUNS.split("|"):
            forms.add(n)
            forms.add(irregular.get(n, n[:-1] if n.endswith("s") else n))
        nouns = "|".join(sorted(forms, key=len, reverse=True))
        aud = (getattr(brief, "target_audience", None) or "") if brief is not None else ""
        extra = [w for w in tokens(aud) if len(w) > 3 and w.endswith("s") and w not in STOPWORDS]
        extra += [w[:-1] for w in extra]
        if extra:
            nouns = nouns + "|" + "|".join(sorted(set(re.escape(w) for w in extra)))
        return nouns

    @classmethod
    def subject_predicate(cls, text: str, brief) -> Optional[str]:
        """
        For a sentence whose grammatical subject is the product (its name, its
        short brand name, 'it', 'our app', or 'With <name>, you ...'), return the
        predicate that asserts something about it. Returns None for sentences that
        only mention the name ('Meet X', 'Discover X') or that are disclaimers.
        This catches capability assertions that use no capability keyword.
        """
        raw = text.strip()
        low = raw.lower()
        tail = None
        free_form = False   # predicate after an introducer or a colon needs no verb check
        for name in cls.subject_names(brief):
            m = re.search(r"(?<![a-z0-9])" + re.escape(name.lower()) + r"(?![a-z0-9])", low)
            if m:
                before, after = low[:m.start()], low[m.end():]
                if re.match(SUBJECT_INTRODUCERS, before) and after.lstrip().startswith(","):
                    tail = after.lstrip()[1:]          # "With PaySync, you never miss a payment"
                    free_form = True
                    break
                # The name must be the grammatical subject: sentence-initial, or right
                # after an introductory clause ("At its core, X ..."), optionally
                # preceded by an article. "understanding X starts ..." is not.
                if re.match(r"^((?:[\w'\- ]+,\s*)?(?:the\s+|new\s+|introducing\s+)?)$", before):
                    tail = after
                break
        if tail is None:
            m = re.match(SELF_REFERENCE, low)
            if not m:
                return None
            # For a topic that is a subject area rather than a product, "it" is not
            # a product; only explicit product self-reference ("our app") counts.
            if brief is not None and not cls.is_product_brief(brief) and m.group(0) == "it":
                return None
            tail = low[m.end():]
        elif brief is not None and not cls.is_product_brief(brief):
            # Sentences about a subject area are explanations, not product claims.
            return None
        tail = tail.strip()
        if tail.startswith(":"):
            tail = tail[1:]
            free_form = True
        elif tail.startswith(","):
            return None
        words = tokens(tail)
        while words and words[0] in PREDICATE_SKIP:
            words = words[1:]
        if not words:
            return None
        joined = " ".join(words)
        if re.match(NEGATION_START, joined):
            return None
        first = words[0]
        third_person = len(first) > 3 and first.endswith("s") and not first.endswith(("ss", "us", "is"))
        if not (free_form or first in PREDICATE_VERB_STARTS or third_person):
            return None
        for ph in NEUTRAL_PHRASES:
            joined = re.sub(ph, " ", joined)
        return joined.strip() or None

    @classmethod
    def _predicate_content(cls, predicate: str, brief) -> List[str]:
        connectives = {_stem(w) for w in NEUTRAL_CONNECTIVES}
        audience = set(content_tokens(getattr(brief, "target_audience", "") or "")) if brief is not None else set()
        subjective = {_stem(w) for w in SUBJECTIVE_WORDS}
        out = []
        for t in content_tokens(predicate):
            if t in connectives or t in audience or t in subjective:
                continue
            out.append(t)
        return out

    # ------------------------------------------------------------------
    # Detection
    # ------------------------------------------------------------------
    @classmethod
    def detect(cls, text: str, brief=None) -> List[Detection]:
        low = text.lower()
        found: List[Detection] = []
        seen = set()

        def add(kind, cat, matched):
            key = (kind, matched)
            if key not in seen:
                seen.add(key)
                found.append(Detection(kind, cat, matched))

        for cat, pats in RISK_PATTERNS.items():
            for pat in pats:
                for m in re.finditer(pat, low):
                    add("risk", cat, m.group(0))
        for name in INTEGRATION_NAMES:
            if re.search(r"\b" + re.escape(name) + r"\b", low):
                add("product_integration", ClaimCategory.PRODUCT_INTEGRATION, name)
        if not any(d.kind == "product_integration" for d in found) and re.search(INTEGRATION_VERBS, low):
            m = re.search(INTEGRATION_VERBS, low)
            add("product_integration", ClaimCategory.PRODUCT_INTEGRATION, m.group(0))

        cap = None
        for pat in CAPABILITY_TERMS:
            m = re.search(pat, low)
            if m:
                cap = m.group(0)
                break
        refers = cls.refers_to_subject(text, brief)
        if cap is None and refers:
            # Generic subject-predicate check: any predicate about the product that
            # carries content (not just subjective adjectives) is a product assertion.
            pred = cls.subject_predicate(text, brief)
            if pred and cls._predicate_content(pred, brief):
                cap = pred
            elif brief is None:
                stripped = _strip_phrase(low, cls._topic(brief).lower() or None)
                m = re.search(CAPABILITY_VERBS, stripped)
                if m:
                    cap = m.group(0)
        if cap is not None:
            add("product_capability", ClaimCategory.PRODUCT_FEATURE, cap)

        figurative = cls.is_figurative(text) and not refers
        hedged = cls.is_hedged(text)
        hypothetical = cls.has_hypothetical_framing(text)

        # Superiority / market-leading / comparisons with alternatives
        if not figurative:
            for pat in SUPERIORITY_PATTERNS:
                m = re.search(pat, low)
                if m:
                    add("superiority", ClaimCategory.COMPETITIVE_COMPARISON, m.group(0))
            for m in re.finditer(r"\b(?:the|our|its|world'?s)\s+([a-z]+est)\b", low):
                if m.group(1) not in NOT_SUPERLATIVE:
                    add("superiority", ClaimCategory.COMPETITIVE_COMPARISON, m.group(0))
            for m in re.finditer(r"\b([a-z]{3,}er|more\s+[a-z]+|less\s+[a-z]+|fewer\s+[a-z]+)\s+than\b", low):
                head = m.group(1).split()[0]
                if head not in NOT_COMPARATIVE:
                    add("superiority", ClaimCategory.COMPETITIVE_COMPARISON, m.group(0))

        # Popularity / preference
        for pat in POPULARITY_PATTERNS:
            m = re.search(pat, low)
            if m:
                add("popularity", ClaimCategory.CUSTOMER_EVIDENCE, m.group(0))

        # Audience-wide generalisations
        if not figurative and not hypothetical:
            nouns = cls._audience_nouns(brief)
            m = re.search(AUDIENCE_QUANTIFIERS.replace("{nouns}", nouns), low)
            if m:
                add("audience_generalization", ClaimCategory.GENERAL_FACTUAL_ASSERTION, m.group(0))
            m = re.search(AUDIENCE_PRONOUNS, low)
            if m and not hedged:
                add("audience_generalization", ClaimCategory.GENERAL_FACTUAL_ASSERTION, m.group(0))
            if not hedged:
                # Bare generic plural subject: "Freelancers hate chasing invoices."
                plural = "|".join(sorted({n for n in nouns.split("|") if n.endswith("s") or n in ("people", "children", "men", "women")}, key=len, reverse=True))
                m = re.match(r"^(?!(?:for|to|in|as|with|by|at|on|when|if|because|while|after|before|once|from|of|the|a|an)\b)(?:[a-z-]+\s+)?(" + plural + r")\s+(?!and\b|or\b|who\b|that\b|with\b|in\b|for\b|of\b|at\b|on\b|deserve\b|should\b|need\b)([a-z']+)", low)
                if m:
                    add("audience_generalization", ClaimCategory.GENERAL_FACTUAL_ASSERTION, m.group(0))

        # Statistics and quantities about the world (illustrative numbers inside an
        # explicitly hypothetical frame are not presented as facts)
        for pat in ([] if hypothetical else STATISTIC_PATTERNS):
            m = re.search(pat, low)
            if m:
                add("statistic", ClaimCategory.INDUSTRY_STATISTIC, m.group(0))
        for m in ([] if hypothetical else re.finditer(r"(?<![\w$])(\d[\d,.]*)(?![\w%])", low)):
            prefix = low[:m.start()].rstrip()
            if re.search(r"\b" + NUMBER_LABELS + r"\.?$", prefix) or prefix.endswith("#"):
                continue
            if not any(d.kind == "statistic" and m.group(1) in d.matched for d in found):
                add("statistic", ClaimCategory.INDUSTRY_STATISTIC, m.group(1))

        # Evidential framing: assertions presented as established fact
        for pat in ESTABLISHED_FACT_PATTERNS:
            m = re.search(pat, low)
            if m:
                add("established_fact", ClaimCategory.GENERAL_FACTUAL_ASSERTION, m.group(0))

        # Unhedged absolutes
        if not figurative and not hedged and not hypothetical:
            for pat in ABSOLUTE_PATTERNS:
                m = re.search(pat, low)
                if m:
                    add("absolute", ClaimCategory.GENERAL_FACTUAL_ASSERTION, m.group(0))

        for i, d in enumerate(getattr(brief, "disallowed_claims", []) or [] if brief is not None else []):
            d_c = content_tokens(d)
            if d_c and _contains_sequence(content_tokens(text), d_c):
                add("disallowed", ClaimCategory.GENERAL_STATEMENT, d)
        return found

    # ------------------------------------------------------------------
    # Support (phrase-level)
    # ------------------------------------------------------------------
    @classmethod
    def assess(cls, text: str, brief, is_cta: bool = False,
               evidence: Optional[List[Evidence]] = None) -> ClaimAssessment:
        """
        ``evidence`` restricts support to the given items (used to check that the
        evidence a claim record cites actually supports it).
        """
        a = ClaimAssessment(text=text, is_cta=is_cta)
        a.detections = cls.detect(text, brief)
        a.refers_to_subject = cls.refers_to_subject(text, brief)
        if brief is None:
            a.unsupported = list(a.detections)
            return a

        topic = cls._topic(brief)
        claim_seq = content_tokens(_strip_phrase(text, topic))
        if evidence is None:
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
            if d.kind == "product_capability" and len(d.matched.split()) > 1:
                d_tokens = set(cls._predicate_content(d.matched, brief))
            else:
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

        if origin == "metaphor" or cls.is_figurative(text):
            return meta(ClaimCategory.CREATIVE_METAPHOR, ClaimSourceType.CREATIVE_INTERPRETATION,
                        ClaimVerificationStatus.CREATIVE_LICENSE, ref="creative_license:metaphor", conf=0.95)

        cta_ev = next((e for e in a.supports if e.kind == "cta"), None)
        if cta_ev is not None:
            return meta(ClaimCategory.CALL_TO_ACTION, ClaimSourceType.USER_BRIEF_EXPLICIT,
                        ClaimVerificationStatus.USER_SUPPLIED, ref=cta_ev.reference, ev=cta_ev.text)
        if is_cta or origin == "generated_cta":
            return meta(ClaimCategory.CALL_TO_ACTION, ClaimSourceType.USER_BRIEF_INFERRED,
                        ClaimVerificationStatus.UNVERIFIED, conf=0.9)

        if origin == "generated_positioning" or cls.is_opinion(text):
            return meta(ClaimCategory.PERSUASIVE_OPINION, ClaimSourceType.CREATIVE_INTERPRETATION,
                        ClaimVerificationStatus.CREATIVE_LICENSE, ref="creative_license:subjective_positioning",
                        conf=0.85, note="Subjective positioning; asserts no checkable fact.")

        if origin == "generated_concept":
            return meta(ClaimCategory.TECHNICAL_EXPLANATION, ClaimSourceType.USER_BRIEF_INFERRED,
                        ClaimVerificationStatus.UNVERIFIED, conf=0.85,
                        note="Unverified: general explanation of the subject area, not backed by supplied evidence "
                             "and not a claim about a specific product.")

        return meta(ClaimCategory.GENERAL_STATEMENT, ClaimSourceType.USER_BRIEF_INFERRED,
                    ClaimVerificationStatus.UNVERIFIED, conf=0.85,
                    note=None if cls.is_hedged(text) else
                    "Unverified: stated without qualification and not backed by supplied evidence.")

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

    @classmethod
    def resolve_reference(cls, reference: Optional[str], brief) -> Optional[Evidence]:
        """Resolve 'brief.explicit_features[0]' etc. to the evidence it names."""
        if not reference or brief is None:
            return None
        ref = reference.strip()
        m = re.match(r"^brief\.(verified_claims|explicit_features)\[(\d+)\]$", ref)
        if m:
            field_name, idx = m.group(1), int(m.group(2))
            values = getattr(brief, field_name, []) or []
            if idx < len(values) and values[idx] and values[idx].strip():
                kind = "verified" if field_name == "verified_claims" else "explicit_feature"
                return Evidence(kind, ref, values[idx].strip())
            return None
        if ref == "brief.prompt":
            return Evidence("prompt", ref, (getattr(brief, "prompt", None) or "").strip())
        if ref == "brief.call_to_action":
            cta = (getattr(brief, "call_to_action", None) or "").strip().rstrip(".!")
            return Evidence("cta", ref, cta) if cta else None
        return None

    @classmethod
    def evidence_supports(cls, text: str, brief, reference: Optional[str], evidence_text: Optional[str]) -> Tuple[bool, str]:
        """
        Check the evidence a claim record itself cites. Returns (ok, reason).
        The cited text must exist at the cited brief field, and that evidence alone
        must support the claim (phrase-level). Attaching unrelated evidence fails.
        """
        resolved = cls.resolve_reference(reference, brief)
        if resolved is None:
            return False, "reference_unresolvable"
        if resolved.kind == "prompt":
            sentences = [Evidence("prompt", "brief.prompt", s.rstrip(".!?").strip())
                         for s in split_sentences(resolved.text) if s.strip()]
            if evidence_text:
                norm = _norm(evidence_text)
                sentences = [e for e in sentences if _norm(e.text) == norm or norm in _norm(e.text)]
                if not sentences:
                    return False, "evidence_not_in_reference"
                if not any(_norm(e.text) == norm for e in sentences):
                    sentences = [Evidence("prompt", "brief.prompt", evidence_text.strip().rstrip(".!?"))]
            candidates = sentences
        else:
            if evidence_text and _norm(evidence_text) != _norm(resolved.text):
                return False, "evidence_not_in_reference"
            candidates = [resolved]
        a = cls.assess(text, brief, is_cta=resolved.kind == "cta", evidence=candidates)
        if not a.supports:
            return False, "unrelated_evidence"
        if a.unsupported:
            return False, "evidence_does_not_cover_claim"
        return True, "ok"

    @staticmethod
    def has_hypothetical_framing(text: str) -> bool:
        return bool(re.search(HYPOTHETICAL_FRAMES, (text or "").strip().lower()))
