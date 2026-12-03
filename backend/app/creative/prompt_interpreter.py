"""
Prompt interpreter: separates what the user wants SAID from what they want SHOWN or HEARD.

A user prompt mixes several kinds of text:
  * instructions to the tool ("Create a 25-second cinematic vertical brand film titled ...")
  * format settings ("FORMAT: 9:16 vertical", "30 seconds")
  * visual directions ("dark moody lighting, slow push-in on the house")
  * audio directions ("deep bass hits", "epic music", "female British voice")
  * script lines that must be spoken ("VO: Some are born ready.")
  * per-scene breakdowns ("Scene 1: ...")

Only script lines may be read aloud verbatim. Everything else steers the plan.
This module runs locally with no external calls, so it works for every provider
(Grok, Gemini and the built-in engine) and also when the AI is unavailable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

# --- vocabulary -------------------------------------------------------------

_INSTRUCTION_START = re.compile(
    r"^\s*(?:please\s+|can you\s+|could you\s+|i\s+(?:want|need|would like)(?:\s+you)?\s+(?:to\s+)?|let'?s\s+|help me\s+)?"
    r"(?:create|make|generate|produce|build|design|write|render|give me|show me|do|craft|film|shoot|edit|turn)\b",
    re.IGNORECASE,
)
_VIDEO_KIND = re.compile(
    r"\b(brand film|short film|film|video|reel|short|tiktok|ad|advert|commercial|promo|trailer|teaser|explainer|"
    r"story|documentary|music video|clip|montage|animation|presentation|intro|outro|vlog|spot)s?\b",
    re.IGNORECASE,
)
_FORMAT_WORDS = re.compile(
    r"\b(\d+\s*(?:-\s*)?(?:second|sec|s|minute|min)s?\b(?:\s*long)?|vertical|horizontal|landscape|portrait|square|"
    r"9\s*:\s*16|16\s*:\s*9|1\s*:\s*1|4\s*:\s*5|1080p|720p|4k|hd|fps|format|aspect ratio|resolution)",
    re.IGNORECASE,
)
_STYLE_WORDS = [
    "cinematic", "epic", "moody", "dark", "bright", "minimal", "minimalist", "luxury", "luxurious", "elegant",
    "gritty", "raw", "dreamy", "warm", "cozy", "cosy", "futuristic", "retro", "vintage", "neon", "cyberpunk",
    "anime", "cartoon", "illustrated", "illustration", "3d", "realistic", "photorealistic", "documentary",
    "playful", "bold", "calm", "serene", "dramatic", "emotional", "inspiring", "motivational", "energetic",
    "aggressive", "intense", "mysterious", "romantic", "nostalgic", "clean", "modern", "editorial", "golden hour",
    "black and white", "monochrome", "pastel", "vibrant", "high contrast", "slow motion", "fast paced", "fast-paced",
]
_VISUAL_CUES = re.compile(
    r"\b(visual|visuals|shot|shots|camera|close-?up|wide shot|aerial|drone|pan|push[- ]in|zoom|lighting|light|lit|"
    r"colou?r|palette|scene shows|show|showing|footage|b-?roll|frame|framing|background|silhouette|slow[- ]?mo(?:tion)?|"
    r"look|aesthetic|style|tone|grade|graded|texture|typography|font|text on screen|on-screen)\b",
    re.IGNORECASE,
)
_AUDIO_CUES = re.compile(
    r"\b(sound|sounds|sfx|sound effects?|audio|music|soundtrack|score|beat|bass|drums?|whoosh|swoosh|boom|riser|hit|hits|"
    r"impact|heartbeat|ambience|ambient|piano|strings|orchestral|synth|lo-?fi|hip[- ]hop|trap|silence)\b",
    re.IGNORECASE,
)
_VOICE_CUES = re.compile(
    r"\b(voice|voiceover|voice-over|narrator|narration|narrated|tts|accent|speaker|male|female|man|woman|deep voice|"
    r"british|american|australian|whisper|whispered)\b",
    re.IGNORECASE,
)
_SECTION_HEADER = re.compile(
    r"^\s*(?:#+\s*)?(format|visuals?|style|look|mood|tone|sound|sounds|sfx|audio|music|voice|voiceover|vo|narration|script|"
    r"cta|call to action|text|on-?screen text|title|audience|scenes?|shots?|notes?|brand|colou?rs?|duration|length)\s*[:\-–—]?\s*$",
    re.IGNORECASE,
)
_INLINE_LABEL = re.compile(
    r"^\s*[-*•]?\s*(format|visuals?|style|look|mood|tone|sound|sounds|sfx|audio|music|voice|voiceover|vo|v\.o\.|narration|"
    r"narrator|script|cta|call to action|text|on-?screen(?: text)?|title|audience|colou?rs?|duration|length|camera)\s*[:\-–—]\s*(.+)$",
    re.IGNORECASE,
)
_SCENE_LABEL = re.compile(r"^\s*[-*•]?\s*(?:scene|shot|beat|part)\s*(\d+)\s*(?:\([^)]*\))?\s*[:\-–—.]?\s*(.*)$", re.IGNORECASE)
_QUOTED = re.compile(r"[\"“”']([^\"“”']{3,200})[\"“”']")
_SAY = re.compile(r"(?:\b(?:say|says|saying|said|narrat(?:e|es|ing|ion|or)|voice ?-?over|vo|v\.o\.|script)\b)\s*[:,]?\s*[\"“]([^\"”]{3,300})[\"”]", re.IGNORECASE)
_TITLED = re.compile(r"\b(?:titled|called|named|title[d]?\s*:)\s*[\"“']?([^\"”'\n.]{2,80})[\"”']?", re.IGNORECASE)
_ABOUT = re.compile(r"\b(?:about|on|for|featuring|showcasing|showing|of|around|celebrating|introducing|promoting)\s+(.+)$", re.IGNORECASE)

MUSIC_MOOD_WORDS = [
    ("suspense", ["suspense", "thriller", "tense", "mystery", "mysterious", "dark", "horror", "eerie", "ominous"]),
    ("cinematic", ["cinematic", "epic", "trailer", "dramatic", "orchestral", "heroic", "powerful", "intense", "built different", "motivational"]),
    ("technology", ["tech", "futuristic", "cyber", "electronic", "digital", "synth", "neon", "sci-fi", "glitch"]),
    ("corporate", ["corporate", "professional", "business", "clean", "upbeat"]),
    ("documentary", ["documentary", "calm", "inspiring", "reflective", "emotional", "piano", "serene", "nature"]),
    ("lo_fi", ["lofi", "lo-fi", "lo fi", "chill", "relaxed", "cozy", "cosy", "laid back", "hip hop", "hip-hop"]),
]

SFX_WORDS = [
    ("sub_boom", ["bass", "boom", "drop", "hit", "hits", "thud", "slam", "impact"]),
    ("whoosh", ["whoosh", "swoosh", "swish", "transition"]),
    ("riser", ["riser", "build up", "build-up", "rising", "tension"]),
    ("shimmer", ["shimmer", "sparkle", "magic", "chime", "twinkle", "glow"]),
    ("heartbeat", ["heartbeat", "heart beat", "pulse"]),
    ("tick", ["tick", "clock", "ticking", "countdown"]),
    ("digital", ["glitch", "digital", "data", "computer"]),
    ("mechanical", ["door", "mechanical", "machine"]),
    ("metal", ["metal", "clang", "steel"]),
    ("click", ["click", "ui", "tap", "button"]),
    ("laser", ["laser", "zap"]),
]


@dataclass
class SceneDirection:
    index: int
    visual: str = ""
    narration: str = ""
    on_screen_text: str = ""
    sfx: str = ""
    raw: str = ""


@dataclass
class PromptInterpretation:
    subject: str = ""
    title: Optional[str] = None
    video_kind: Optional[str] = None
    style_words: List[str] = field(default_factory=list)
    visual_directions: List[str] = field(default_factory=list)
    audio_directions: List[str] = field(default_factory=list)
    voice_directions: List[str] = field(default_factory=list)
    script_lines: List[str] = field(default_factory=list)
    on_screen_text: List[str] = field(default_factory=list)
    scenes: List[SceneDirection] = field(default_factory=list)
    cta: Optional[str] = None
    audience: Optional[str] = None
    duration_seconds: Optional[float] = None
    aspect_ratio: Optional[str] = None
    music_mood: Optional[str] = None
    sfx_requests: List[str] = field(default_factory=list)
    voice_gender: Optional[str] = None
    voice_accent: Optional[str] = None
    instruction_text: List[str] = field(default_factory=list)
    is_directive: bool = False
    is_vague: bool = False
    subject_from_scenes: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def summary_for_model(self) -> str:
        """Compact, labelled block given to the language model."""
        lines = [f"- Subject (what the video is ABOUT): {self.subject or 'not stated'}"]
        if self.title:
            lines.append(f"- Title to display (on screen, not necessarily spoken): {self.title}")
        if self.video_kind:
            lines.append(f"- Kind of video: {self.video_kind}")
        if self.style_words:
            lines.append(f"- Look and feel: {', '.join(self.style_words)}")
        if self.visual_directions:
            lines.append("- Visual directions (SHOW these, never read them aloud): " + " | ".join(self.visual_directions))
        if self.audio_directions:
            lines.append("- Sound/music directions (use for audio, never read aloud): " + " | ".join(self.audio_directions))
        if self.voice_directions:
            lines.append("- Voice directions: " + " | ".join(self.voice_directions))
        if self.script_lines:
            lines.append("- Script lines the user wrote (speak these VERBATIM, in order): " + " | ".join(f'"{s}"' for s in self.script_lines))
        if self.on_screen_text:
            lines.append("- On-screen text the user wants: " + " | ".join(self.on_screen_text))
        for sd in self.scenes:
            parts = [p for p in (
                f"visual: {sd.visual}" if sd.visual else "",
                f"voiceover: \"{sd.narration}\"" if sd.narration else "",
                f"text: {sd.on_screen_text}" if sd.on_screen_text else "",
                f"sound: {sd.sfx}" if sd.sfx else "",
            ) if p]
            lines.append(f"- User's scene {sd.index}: " + "; ".join(parts or [sd.raw]))
        if self.cta:
            lines.append(f"- Call to action: {self.cta}")
        if self.audience:
            lines.append(f"- Audience: {self.audience}")
        if self.instruction_text:
            lines.append("- Instruction text (NEVER speak or display any of this): " + " | ".join(self.instruction_text[:4]))
        if self.is_vague:
            lines.append("- The prompt is short: invent a beautiful, specific concept around the subject yourself.")
        return "\n".join(lines)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip(" \t-–—:;,.")


def _line(text: str) -> str:
    """A spoken line: trimmed, unquoted, with terminal punctuation kept or added."""
    t = re.sub(r"\s+", " ", text or "").strip().strip("\"“”").strip()
    if t and t[-1] not in ".!?…":
        t += "."
    return t


def _sentences(line: str) -> List[str]:
    """Split on sentence ends that are not inside quotes."""
    out, buf, in_q = [], "", False
    for i, ch in enumerate(line):
        buf += ch
        if ch in "\"“”":
            in_q = not in_q if ch == '"' else (ch == "“")
        if ch in ".!?" and not in_q and (i + 1 == len(line) or line[i + 1].isspace()):
            if buf.strip():
                out.append(buf.strip())
            buf = ""
    if buf.strip():
        out.append(buf.strip())
    return out


def _clauses(sentence: str) -> List[str]:
    parts = [_clean(p) for p in re.split(r",|;|\band\b(?=\s+(?:a|an|the)?\s*\w+\s+(?:music|voice|sound|bass|shots?|lighting))", sentence)]
    return [p for p in parts if p]


def _strip_format(text: str) -> str:
    t = _FORMAT_WORDS.sub(" ", text)
    return _clean(re.sub(r"\(\s*\)", " ", t))


class PromptInterpreter:
    """Deterministic parser: same prompt, same interpretation."""

    @classmethod
    def interpret(cls, topic: Optional[str], prompt: Optional[str]) -> PromptInterpretation:
        raw = (prompt or "").strip()
        topic = (topic or "").strip()
        if not raw:
            raw = topic
        interp = PromptInterpretation()
        if not raw:
            return interp

        lower = raw.lower()
        interp.is_directive = bool(_INSTRUCTION_START.match(raw)) or bool(re.match(r"^\s*(a|an)\s+\w+.*\b(video|film|reel|ad)\b", lower))

        # Format
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:-\s*)?(second|sec|s|minute|min)s?\b", lower)
        if m:
            val = float(m.group(1))
            interp.duration_seconds = val * 60 if m.group(2).startswith("min") else val
        for pat, ar in ((r"9\s*:\s*16|vertical|portrait|tiktok|reel|shorts", "9:16"), (r"16\s*:\s*9|horizontal|landscape|youtube video", "16:9"),
                        (r"\b1\s*:\s*1\b|square", "1:1"), (r"4\s*:\s*5", "4:5")):
            if re.search(pat, lower):
                interp.aspect_ratio = ar
                break
        km = _VIDEO_KIND.search(raw)
        if km:
            interp.video_kind = km.group(1).lower()

        # Title
        tm = _TITLED.search(raw)
        if tm:
            interp.title = _clean(tm.group(1))

        # Line-by-line classification with section headers
        section = None
        current_scene: Optional[SceneDirection] = None
        lines = [ln for ln in re.split(r"\n+", raw) if ln.strip()]
        free_sentences: List[str] = []
        for ln in lines:
            sm = _SCENE_LABEL.match(ln)
            if sm and (sm.group(2) or "").strip() != "" or (sm and section in ("scenes", "scene", "shots", "shot")):
                current_scene = SceneDirection(index=int(sm.group(1)), raw=_clean(sm.group(2)))
                interp.scenes.append(current_scene)
                cls._fill_scene(current_scene, sm.group(2))
                section = "scenes"
                continue
            hm = _SECTION_HEADER.match(ln)
            if hm:
                section = hm.group(1).lower()
                current_scene = None if section not in ("scenes", "scene", "shots", "shot") else current_scene
                continue
            im = _INLINE_LABEL.match(ln)
            if im:
                label, value = im.group(1).lower(), _clean(im.group(2))
                if current_scene is not None and section == "scenes":
                    cls._assign_scene_label(current_scene, label, value)
                else:
                    cls._assign_label(interp, label, value)
                continue
            if current_scene is not None and section == "scenes" and re.match(r"^\s*[-*•]", ln):
                cls._fill_scene(current_scene, ln)
                continue
            if section and section not in ("notes", "note"):
                cls._assign_label(interp, section, _clean(re.sub(r"^\s*[-*•]\s*", "", ln)))
                continue
            free_sentences.extend(_sentences(ln))

        # Free sentences: quoted "say" lines are script; others are instruction/visual/audio/voice/subject.
        for s in free_sentences:
            said = _SAY.findall(s)
            for q in said:
                interp.script_lines.append(_line(q))
            if said:
                s = _SAY.sub("", s)
            if _INSTRUCTION_START.match(_clean(s)):
                cls._classify_sentence(interp, s)
                continue
            for clause in _clauses(s):
                cls._classify_sentence(interp, clause)

        # Subject
        interp.subject = cls._extract_subject(interp, topic, raw)

        # Style words
        found = []
        for w in _STYLE_WORDS:
            if re.search(r"\b" + re.escape(w) + r"\b", lower) and w not in found:
                found.append(w)
        interp.style_words = found[:8]

        # Music mood, SFX, voice
        directions_text = " ".join(interp.audio_directions + interp.style_words + [lower]).lower()
        audio_text = " ".join(interp.audio_directions).lower()
        for mood, words in MUSIC_MOOD_WORDS:
            if any(re.search(r"\b" + re.escape(w) + r"\b", audio_text) for w in words):
                interp.music_mood = mood
                break
        if not interp.music_mood:
            for mood, words in MUSIC_MOOD_WORDS:
                if any(re.search(r"\b" + re.escape(w) + r"\b", directions_text) for w in words):
                    interp.music_mood = mood
                    break
        sfx_text = " ".join(interp.audio_directions + [sd.sfx for sd in interp.scenes]).lower()
        for name, words in SFX_WORDS:
            if any(re.search(r"\b" + re.escape(w) + r"\b", sfx_text) for w in words):
                interp.sfx_requests.append(name)
        voice_text = " ".join(interp.voice_directions).lower() or lower
        if re.search(r"\b(female|woman|girl|her voice|she)\b", voice_text):
            interp.voice_gender = "female"
        elif re.search(r"\b(male|man|guy|deep voice|his voice)\b", voice_text):
            interp.voice_gender = "male"
        if re.search(r"\b(british|uk|english accent|london)\b", voice_text):
            interp.voice_accent = "british"
        elif re.search(r"\b(american|us accent)\b", voice_text):
            interp.voice_accent = "american"

        content_words = len(re.findall(r"[A-Za-z']+", _strip_format(raw)))
        interp.is_vague = (content_words <= 14 and not interp.script_lines and not interp.scenes)
        return interp

    # -- helpers --

    @staticmethod
    def _assign_label(interp: PromptInterpretation, label: str, value: str) -> None:
        if not value:
            return
        label = label.replace(".", "")
        if label in ("vo", "voiceover", "narration", "script", "narrator") and not _VOICE_CUES.search(value[:40]) or label == "script":
            for q in (_QUOTED.findall(value) or [value]):
                interp.script_lines.append(_line(q))
        elif label in ("vo", "voiceover", "narration", "narrator", "voice"):
            interp.voice_directions.append(value)
        elif label in ("sound", "sounds", "sfx", "audio", "music"):
            interp.audio_directions.append(value)
        elif label in ("visual", "visuals", "style", "look", "mood", "tone", "colour", "colours", "color", "colors", "camera"):
            interp.visual_directions.append(value)
        elif label in ("text", "on-screen", "onscreen", "on-screen text", "onscreen text", "title"):
            if label == "title" and not interp.title:
                interp.title = value.strip("\"“”'")
            else:
                interp.on_screen_text.append(value.strip("\"“”'"))
        elif label in ("cta", "call to action"):
            interp.cta = value.strip("\"“”'")
        elif label == "audience":
            interp.audience = value
        elif label in ("format", "duration", "length"):
            interp.instruction_text.append(value)
        elif label == "brand":
            interp.visual_directions.append(f"brand: {value}")

    @staticmethod
    def _assign_scene_label(sd: SceneDirection, label: str, value: str) -> None:
        label = label.replace(".", "")
        if label in ("vo", "voiceover", "narration", "narrator", "script"):
            sd.narration = _line(" ".join(_QUOTED.findall(value)) or value)
        elif label in ("text", "on-screen", "on-screen text", "onscreen", "title"):
            sd.on_screen_text = value.strip("\"“”'")
        elif label in ("sound", "sounds", "sfx", "audio", "music"):
            sd.sfx = value
        else:
            sd.visual = (sd.visual + "; " + value).strip("; ") if sd.visual else value

    @classmethod
    def _fill_scene(cls, sd: SceneDirection, text: str) -> None:
        text = re.sub(r"^\s*[-*•]\s*", "", text or "").strip()
        if not text:
            return
        im = _INLINE_LABEL.match(text)
        if im:
            cls._assign_scene_label(sd, im.group(1).lower(), _clean(im.group(2)))
            return
        said = _SAY.findall(text)
        if said:
            sd.narration = _line(" ".join(said))
            text = _SAY.sub("", text)
        for clause in _clauses(text):
            if _AUDIO_CUES.search(clause) and not _VISUAL_CUES.search(clause):
                sd.sfx = (sd.sfx + "; " + clause).strip("; ")
            else:
                sd.visual = (sd.visual + "; " + clause).strip("; ")

    @staticmethod
    def _classify_sentence(interp: PromptInterpretation, s: str) -> None:
        st = _clean(s)
        if not st:
            return
        if _INSTRUCTION_START.match(st) or (_VIDEO_KIND.search(st) and _FORMAT_WORDS.search(st)):
            interp.instruction_text.append(st)
            # A directive sentence may still carry visual/audio direction after "with ..."
            m = re.search(r"\bwith\s+(.+)$", st, re.IGNORECASE)
            if m:
                tail = _clean(m.group(1))
                if _AUDIO_CUES.search(tail):
                    interp.audio_directions.append(tail)
                elif _VISUAL_CUES.search(tail) or any(w in tail.lower() for w in _STYLE_WORDS):
                    interp.visual_directions.append(tail)
            return
        if _VOICE_CUES.search(st) and re.search(r"\b(voice|narrat|accent|tts|speaker)\w*", st, re.IGNORECASE):
            interp.voice_directions.append(st)
        elif _AUDIO_CUES.search(st) and not _VISUAL_CUES.search(st):
            interp.audio_directions.append(st)
        elif _VISUAL_CUES.search(st):
            interp.visual_directions.append(st)
        elif re.search(r"\b(audience|for people who|targeting|aimed at)\b", st, re.IGNORECASE):
            interp.audience = st
        else:
            # Descriptive sentence about the subject: context, not narration.
            interp.visual_directions.append(st) if any(w in st.lower() for w in _STYLE_WORDS) else interp.instruction_text.append(st) if _FORMAT_WORDS.search(st) else None
            if not _FORMAT_WORDS.search(st):
                interp.audience = interp.audience  # unchanged; sentence kept as context below
                interp.on_screen_text = interp.on_screen_text
                interp.__dict__.setdefault("_context", []).append(st)

    @classmethod
    def _extract_subject(cls, interp: PromptInterpretation, topic: str, raw: str) -> str:
        # Title is the strongest signal ("GREG: BUILT DIFFERENT" -> "Greg").
        candidates: List[str] = []
        first = interp.instruction_text[0] if interp.instruction_text else (re.split(r"(?<=[.!?\n])\s+", raw.strip())[0])
        m = _ABOUT.search(re.sub(r"\btitled\b.*$", "", first, flags=re.IGNORECASE))
        if m:
            parts = re.split(r"\b(?:with|that|which|in a|in the style|using|titled|called|where|for)\b|[,.;:!?]", m.group(1), maxsplit=1)
            subj = parts[0]
            aud = re.search(r"\bfor\s+([^,.;:!?]+)", m.group(1))
            if aud and not interp.audience:
                interp.audience = _clean(aud.group(1))
            subj = _strip_format(subj)
            subj = re.sub(r"^(?:the|a|an)\s+(?=(?:video|film|reel)\b)", "", subj, flags=re.IGNORECASE)
            if subj and not _VIDEO_KIND.fullmatch(subj):
                candidates.append(subj)
        if interp.title:
            head = re.split(r"[:\-–—|]", interp.title)[0].strip()
            if head:
                candidates.append(head.title() if head.isupper() else head)
        if topic and not _INSTRUCTION_START.match(topic) and not (raw.startswith(topic) and len(topic.split()) > 6):
            candidates.append(topic)
        if not candidates and interp.scenes:
            first_visual = next((sd.visual for sd in interp.scenes if sd.visual), "")
            if first_visual:
                candidates.append(re.split(r";", first_visual)[0])
                interp.subject_from_scenes = True
        if not candidates:
            # Strip instruction verbs and format words from the first sentence.
            t = _INSTRUCTION_START.sub("", first)
            t = _VIDEO_KIND.sub(" ", _strip_format(t))
            t = re.sub(r"^(?:me|us)?\s*(?:a|an|the|some|one)?\s*(?:thing|something|cool|nice|beautiful|amazing|great)?\s*(?:about|on|of|for)?\s*", "", _clean(t), flags=re.IGNORECASE)
            candidates.append(_clean(t))
        subj = next((c for c in candidates if c and len(c) >= 2), topic or "this story")
        subj = re.sub(r"^(?:a|an|the)\s+(?:cinematic|vertical|short|beautiful|amazing|cool)\s+", "", subj, flags=re.IGNORECASE)
        return _clean(subj)[:80]

    # -- echo detection --

    @staticmethod
    def _tokens(text: str) -> List[str]:
        return re.findall(r"[a-z0-9']+", (text or "").lower())

    @classmethod
    def echoes_instructions(cls, text: str, interp: PromptInterpretation, prompt: Optional[str] = None) -> bool:
        """True when spoken/displayed text repeats the user's instructions instead of telling the story."""
        if not text:
            return False
        if _INSTRUCTION_START.match(text) and _VIDEO_KIND.search(text):
            return True
        if re.search(r"\b\d+\s*-?\s*second\b.*\b(film|video|reel|ad)\b|\bformat\s*[:\-]|\b9\s*:\s*16\b", text, re.IGNORECASE):
            return True
        allowed = set(cls._tokens(" ".join(interp.script_lines + interp.on_screen_text + [interp.title or "", interp.cta or ""])))
        tokens = cls._tokens(text)
        if len(tokens) < 4:
            return False
        sources = list(interp.instruction_text) + list(interp.visual_directions) + list(interp.audio_directions) + list(interp.voice_directions)
        for src in sources:
            st = cls._tokens(src)
            if len(st) < 5:
                continue
            grams = {tuple(st[i:i + 5]) for i in range(len(st) - 4)}
            hits = sum(1 for i in range(len(tokens) - 4) if tuple(tokens[i:i + 5]) in grams and not set(tokens[i:i + 5]) <= allowed)
            if hits >= 1:
                return True
        return False


def is_instruction_like_topic(topic: str, prompt: Optional[str]) -> bool:
    t = (topic or "").strip()
    if not t:
        return True
    if _INSTRUCTION_START.match(t):
        return True
    p = (prompt or "").strip()
    return bool(p and p.startswith(t) and len(t.split()) > 6)


def normalized_topic(topic: str, prompt: Optional[str]) -> str:
    """The clean subject to use as the plan topic (keeps normal topics unchanged)."""
    if not is_instruction_like_topic(topic, prompt):
        return topic
    interp = PromptInterpreter.interpret(topic, prompt)
    return interp.subject or topic
