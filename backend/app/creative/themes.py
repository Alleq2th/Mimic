"""
Subject themes for the built-in story engine.

Each theme knows how a subject in that world should LOOK (visual moments for image
generation and the vector fallback), SOUND (music mood, SFX palette) and FEEL
(narration and on-screen lines per story beat). Lines use {S} for the subject.

Copy rules: no statistics, no superlatives, no "every/always/never" claims and no
product capabilities, so the claim auditor has nothing unsupported to flag.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List

BEATS = ("hook", "detail", "emotion", "reveal", "close")

THEMES: Dict[str, Dict[str, Any]] = {
    "home": {
        "keywords": ["house", "home", "apartment", "flat", "villa", "cabin", "mansion", "interior", "real estate", "property",
                     "room", "kitchen", "living room", "bedroom", "garden", "cottage", "loft", "penthouse", "airbnb"],
        "palette": ("#0E0B08", "#F2B66D", "#FFE3B3"),
        "music": "documentary", "voice": "female", "metaphor": "door",
        "sfx": {"hook": ["whoosh", "shimmer"], "detail": ["whoosh"], "emotion": ["shimmer"], "reveal": ["riser", "sub_boom"], "close": ["shimmer"]},
        "style": "warm cinematic architectural photography, soft natural light",
        "lines": {
            "hook": ["Some places hold furniture. Others hold a whole life.", "It starts with a door, and what waits behind it."],
            "detail": ["Morning light finds the kitchen first.", "Quiet corners made for slow Sundays."],
            "emotion": ["This is where the everyday turns into memories.", "Room to breathe. Room to grow."],
            "reveal": ["Welcome to {S}.", "This is {S}."],
            "close": ["Come home to it.", "Your next chapter could start here."],
        },
        "text": {"hook": "MORE THAN WALLS", "detail": "IN THE DETAILS", "emotion": "WHERE LIFE HAPPENS", "reveal": "{T}", "close": "COME HOME"},
        "visuals": {
            "hook": "the exterior of {V} at golden hour, warm light glowing from the windows",
            "detail": "sunlight streaming across a calm kitchen and living space inside {V}, textured wood and linen",
            "emotion": "a cozy lived-in corner of {V} in the evening, lamp light, a blanket on a chair, rain on the window",
            "reveal": "a hero wide shot of {V} at blue hour, every window lit, gentle mist",
            "close": "the front door of {V} slightly open, warm light spilling onto the path",
        },
    },
    "food": {
        "keywords": ["food", "restaurant", "coffee", "cafe", "café", "bakery", "pizza", "burger", "recipe", "chef", "kitchen",
                     "dish", "meal", "latte", "dessert", "cake", "sushi", "bar", "cocktail", "wine", "tea", "brunch"],
        "palette": ("#120B07", "#E8A45C", "#FFD8A8"),
        "music": "lo_fi", "voice": "female", "metaphor": "target",
        "sfx": {"hook": ["whoosh", "click"], "detail": ["shimmer"], "emotion": ["whoosh"], "reveal": ["sub_boom"], "close": ["shimmer"]},
        "style": "mouth-watering food photography, shallow depth of field, warm moody light",
        "lines": {
            "hook": ["Good things take time. Great ones take care.", "It starts with the smell drifting out the door."],
            "detail": ["Fresh ingredients, made by hand.", "Small details you can taste."],
            "emotion": ["The kind of place you come back to.", "Slow down. Stay a while."],
            "reveal": ["This is {S}.", "Welcome to {S}."],
            "close": ["Pull up a chair.", "Come hungry."],
        },
        "text": {"hook": "MADE WITH CARE", "detail": "FRESH. HANDMADE.", "emotion": "STAY A WHILE", "reveal": "{T}", "close": "COME HUNGRY"},
        "visuals": {
            "hook": "steam rising in slow motion from something freshly made, dark background, warm rim light, the world of {V}",
            "detail": "close-up of skilled hands preparing fresh ingredients on a wooden counter, the craft behind {V}",
            "emotion": "friends laughing around a table in warm evening light, the feeling of {V}",
            "reveal": "a hero shot representing {V}, centred on a dark table, dramatic top light",
            "close": "a glowing, inviting entrance at dusk, the welcome of {V}",
        },
    },
    "travel": {
        "keywords": ["travel", "trip", "vacation", "holiday", "beach", "island", "hotel", "resort", "city", "adventure",
                     "destination", "journey", "explore", "road trip", "paris", "tokyo", "bali", "safari", "cruise", "tour"],
        "palette": ("#06111A", "#4FC3F7", "#FFD180"),
        "music": "cinematic", "voice": "male", "metaphor": "portal",
        "sfx": {"hook": ["whoosh", "sub_boom"], "detail": ["whoosh"], "emotion": ["shimmer"], "reveal": ["riser", "sub_boom"], "close": ["whoosh"]},
        "style": "sweeping cinematic travel photography, vivid colour, epic scale",
        "lines": {
            "hook": ["Somewhere out there, the view is waiting.", "Pack light. Leave room for stories."],
            "detail": ["New streets. New light. New you.", "Wake up somewhere brand new."],
            "emotion": ["The moments you will talk about for years.", "Lose track of time, on purpose."],
            "reveal": ["This is {S}.", "Next stop: {S}."],
            "close": ["Go see it for yourself.", "Your journey starts now."],
        },
        "text": {"hook": "THE VIEW IS WAITING", "detail": "NEW LIGHT", "emotion": "LOSE TRACK OF TIME", "reveal": "{T}", "close": "GO"},
        "visuals": {
            "hook": "aerial drone shot over {V} at sunrise, clouds glowing",
            "detail": "a traveller walking through the streets of {V}, golden light, motion blur",
            "emotion": "a quiet viewpoint overlooking {V} at sunset, silhouette of a person",
            "reveal": "an epic wide panorama of {V}, dramatic sky",
            "close": "an open road leading toward {V} at dusk",
        },
    },
    "nature": {
        "keywords": ["nature", "forest", "mountain", "ocean", "sea", "river", "lake", "sunrise", "sunset", "rain", "flower",
                     "tree", "wildlife", "desert", "snow", "waterfall", "earth", "planet earth", "climate", "garden"],
        "palette": ("#06110B", "#7BD389", "#F5E6A8"),
        "music": "documentary", "voice": "male", "metaphor": "target",
        "sfx": {"hook": ["whoosh"], "detail": ["shimmer"], "emotion": ["heartbeat"], "reveal": ["riser", "sub_boom"], "close": ["shimmer"]},
        "style": "breathtaking nature documentary photography, natural light, rich detail",
        "lines": {
            "hook": ["Listen closely. The world is still talking.", "Before the noise, there was this."],
            "detail": ["Light moves slowly here.", "Leaf and ripple, in no hurry."],
            "emotion": ["Some things are worth protecting.", "Stand still long enough, and it finds you."],
            "reveal": ["This is {S}.", "{S}."],
            "close": ["Go outside. Look closer.", "Leave it as beautiful as you found it."],
        },
        "text": {"hook": "LISTEN", "detail": "NO HURRY", "emotion": "WORTH PROTECTING", "reveal": "{T}", "close": "LOOK CLOSER"},
        "visuals": {
            "hook": "mist rolling over {V} at dawn, soft diffused light",
            "detail": "macro close-up of dew and texture in {V}, shallow depth of field",
            "emotion": "a lone figure standing in awe before {V}, golden light",
            "reveal": "a majestic wide shot of {V}, dramatic clouds and light rays",
            "close": "{V} at twilight, first stars appearing",
        },
    },
    "ambition": {
        "keywords": ["built different", "athlete", "gym", "workout", "fitness", "training", "boxing", "football", "soccer",
                     "basketball", "runner", "running", "champion", "hustle", "grind", "discipline", "mindset", "motivation",
                     "unstoppable", "legacy", "winner", "fighter", "sport", "sports", "team", "coach", "warrior"],
        "palette": ("#07080B", "#FFB800", "#FF4D2E"),
        "music": "cinematic", "voice": "male", "metaphor": "target",
        "sfx": {"hook": ["sub_boom", "whoosh"], "detail": ["heartbeat"], "emotion": ["whoosh", "metal"], "reveal": ["riser", "sub_boom"], "close": ["sub_boom"]},
        "style": "gritty high-contrast cinematic sports photography, hard rim light, sweat and grain",
        "lines": {
            "hook": ["The city is still asleep. The work has already started.", "You do not get handed this. You take it."],
            "detail": ["Early mornings. Quiet reps. No audience.", "The quiet work, done anyway."],
            "emotion": ["Setbacks became fuel.", "Doubt got loud. The work got louder."],
            "reveal": ["{S}. Built different.", "This is {S}."],
            "close": ["Stay hungry.", "The next level starts now."],
        },
        "text": {"hook": "BEFORE DAWN", "detail": "NO AUDIENCE", "emotion": "FUEL", "reveal": "{T}", "close": "STAY HUNGRY"},
        "visuals": {
            "hook": "{V} silhouetted against a dark empty street before dawn, breath visible in the cold air",
            "detail": "close-up of {V} training alone in a dim gym, chalk dust in a beam of light",
            "emotion": "{V} pushing through exhaustion in the rain, intense determined expression",
            "reveal": "heroic low-angle portrait of {V} standing tall, dramatic backlight and smoke",
            "close": "{V} walking toward a bright light at the end of a tunnel",
        },
    },
    "fashion": {
        "keywords": ["fashion", "style", "outfit", "clothing", "streetwear", "sneakers", "beauty", "skincare", "makeup",
                     "perfume", "fragrance", "jewelry", "jewellery", "watch", "luxury", "model", "collection", "runway"],
        "palette": ("#0B0909", "#E8D5B5", "#C9A227"),
        "music": "technology", "voice": "female", "metaphor": "target",
        "sfx": {"hook": ["whoosh", "shimmer"], "detail": ["click"], "emotion": ["whoosh"], "reveal": ["sub_boom", "shimmer"], "close": ["shimmer"]},
        "style": "high-end editorial fashion photography, studio lighting, luxurious textures",
        "lines": {
            "hook": ["Style is what you say before you speak.", "Quiet confidence, made visible."],
            "detail": ["Cut, colour, texture. Nothing by accident.", "Details that catch the light."],
            "emotion": ["Wear it like you mean it.", "Made to be remembered."],
            "reveal": ["Introducing {S}.", "This is {S}."],
            "close": ["Make your entrance.", "Own the room."],
        },
        "text": {"hook": "SAY IT WITHOUT WORDS", "detail": "NOTHING BY ACCIDENT", "emotion": "WEAR IT", "reveal": "{T}", "close": "OWN THE ROOM"},
        "visuals": {
            "hook": "editorial portrait featuring {V}, dramatic studio light, deep shadows",
            "detail": "extreme close-up of the texture and detail of {V}, light catching the material",
            "emotion": "a model in motion wearing {V}, fabric flowing, slow motion",
            "reveal": "a hero product shot of {V} on a sculptural plinth, elegant lighting",
            "close": "a confident figure walking away under city lights, featuring {V}",
        },
    },
    "car": {
        "keywords": ["car", "cars", "vehicle", "supercar", "truck", "motorcycle", "motorbike", "driving",
                     "race", "racing", "garage", "electric car", "porsche", "ferrari", "tesla", "bmw", "mercedes"],
        "palette": ("#060708", "#FF3B30", "#C0C7D0"),
        "music": "suspense", "voice": "male", "metaphor": "portal",
        "sfx": {"hook": ["sub_boom"], "detail": ["mechanical"], "emotion": ["whoosh"], "reveal": ["riser", "sub_boom"], "close": ["whoosh"]},
        "style": "dramatic automotive photography, wet asphalt reflections, moody studio light",
        "lines": {
            "hook": ["Some machines are built to move you.", "Turn the key. Feel it wake up."],
            "detail": ["Lines shaped by the wind.", "Curves with a purpose."],
            "emotion": ["The road disappears. Only the drive remains.", "Made for the long way home."],
            "reveal": ["This is {S}.", "Meet {S}."],
            "close": ["Take the long way.", "Drive it to believe it."],
        },
        "text": {"hook": "WAKE IT UP", "detail": "SHAPED BY WIND", "emotion": "THE DRIVE", "reveal": "{T}", "close": "TAKE THE LONG WAY"},
        "visuals": {
            "hook": "headlights of {V} switching on in a dark garage, haze in the light beams",
            "detail": "macro detail of the bodywork of {V}, reflections sliding across the paint",
            "emotion": "{V} speeding along a coastal road at sunset, motion blur",
            "reveal": "hero three-quarter shot of {V} on wet asphalt under dramatic lights",
            "close": "{V} driving into the distance on an empty highway at dusk",
        },
    },
    "music": {
        "keywords": ["music", "song", "album", "single", "artist", "rapper", "singer", "band", "concert", "tour", "beat",
                     "dj", "producer", "festival", "playlist", "ep", "release", "drop"],
        "palette": ("#08060F", "#B388FF", "#00E5FF"),
        "music": "technology", "voice": "male", "metaphor": "communication",
        "sfx": {"hook": ["riser", "sub_boom"], "detail": ["whoosh"], "emotion": ["heartbeat"], "reveal": ["riser", "sub_boom"], "close": ["sub_boom"]},
        "style": "neon-lit concert and studio photography, haze, coloured light beams",
        "lines": {
            "hook": ["Turn it up. You are going to want to hear this.", "It started as a feeling. Then it became a sound."],
            "detail": ["Late nights in the studio.", "Chasing that one moment."],
            "emotion": ["Music you feel before you hear it.", "Lights down. Volume up."],
            "reveal": ["{S}. Out now.", "This is {S}."],
            "close": ["Press play.", "Listen now."],
        },
        "text": {"hook": "TURN IT UP", "detail": "LATE NIGHTS", "emotion": "FEEL IT", "reveal": "{T}", "close": "PRESS PLAY"},
        "visuals": {
            "hook": "a dark stage with a single spotlight hitting {V}, haze swirling",
            "detail": "a moody recording studio at night, glowing mixing desk, {V}",
            "emotion": "a crowd with hands in the air under coloured lights, energy of {V}",
            "reveal": "cinematic portrait of {V} framed by neon light beams",
            "close": "vinyl record spinning in close-up, warm glow, {V}",
        },
    },
    "love_family": {
        "keywords": ["love", "wedding", "family", "baby", "couple", "mother", "mom", "mum", "father", "dad", "friendship",
                     "friends", "anniversary", "birthday", "kids", "children", "grandma", "grandpa", "memories", "valentine"],
        "palette": ("#120A0C", "#F48FB1", "#FFE0B2"),
        "music": "documentary", "voice": "female", "metaphor": "communication",
        "sfx": {"hook": ["shimmer"], "detail": ["whoosh"], "emotion": ["heartbeat"], "reveal": ["shimmer", "sub_boom"], "close": ["shimmer"]},
        "style": "tender cinematic film photography, soft warm light, gentle grain",
        "lines": {
            "hook": ["Some moments stay with you.", "It is the little things you remember."],
            "detail": ["Laughter in the kitchen. Hands held a little longer.", "Ordinary days, quietly perfect."],
            "emotion": ["Time moves fast. Love makes it count.", "Home is a feeling, not a place."],
            "reveal": ["For {S}.", "This is {S}."],
            "close": ["Hold on to these moments.", "Tell them today."],
        },
        "text": {"hook": "REMEMBER THIS", "detail": "LITTLE THINGS", "emotion": "MAKE IT COUNT", "reveal": "{T}", "close": "HOLD ON"},
        "visuals": {
            "hook": "warm candid film photo of {V}, soft window light",
            "detail": "close-up of hands intertwined, {V}, golden afternoon light",
            "emotion": "{V} laughing together outdoors at sunset, lens flare",
            "reveal": "a tender portrait of {V}, soft focus background, warm tones",
            "close": "an old photograph of {V} on a wooden table, fading light",
        },
    },
    "pets": {
        "keywords": ["dog", "puppy", "cat", "kitten", "pet", "pets", "horse", "bird", "animal", "animals", "vet", "paw"],
        "palette": ("#0D0A07", "#FFB74D", "#A5D6A7"),
        "music": "lo_fi", "voice": "female", "metaphor": "target",
        "sfx": {"hook": ["whoosh", "click"], "detail": ["shimmer"], "emotion": ["heartbeat"], "reveal": ["sub_boom", "shimmer"], "close": ["shimmer"]},
        "style": "joyful pet photography, bright natural light, playful energy",
        "lines": {
            "hook": ["Small paws. Big personality.", "Meet the real boss of the house."],
            "detail": ["Morning zoomies. Afternoon naps.", "Curious about absolutely everything."],
            "emotion": ["Loyal, goofy, and completely yours.", "A best friend who lights up when you walk in."],
            "reveal": ["This is {S}.", "Say hello to {S}."],
            "close": ["Give them an extra treat today.", "Follow for more of {S}."],
        },
        "text": {"hook": "BIG PERSONALITY", "detail": "ZOOMIES", "emotion": "BEST FRIEND", "reveal": "{T}", "close": "EXTRA TREAT"},
        "visuals": {
            "hook": "close-up portrait of {V} looking straight at the camera, soft bokeh",
            "detail": "{V} running joyfully across a sunny park in slow motion",
            "emotion": "{V} curled up asleep in a sunbeam on a cozy blanket",
            "reveal": "a heroic portrait of {V} sitting proudly, golden hour backlight",
            "close": "{V} tilting their head curiously, warm light",
        },
    },
    "business": {
        "keywords": ["business", "company", "startup", "brand", "entrepreneur", "founder", "agency", "small business",
                     "shop", "store", "studio", "firm", "consulting", "service", "services", "client", "clients", "launch"],
        "palette": ("#080B10", "#FFB800", "#00F0FF"),
        "music": "corporate", "voice": "male", "metaphor": "target",
        "sfx": {"hook": ["whoosh", "sub_boom"], "detail": ["click"], "emotion": ["whoosh"], "reveal": ["riser", "sub_boom"], "close": ["shimmer"]},
        "style": "polished cinematic commercial photography, clean modern spaces, confident light",
        "lines": {
            "hook": ["Big ideas start small.", "It started with a simple question: what if?"],
            "detail": ["Real people, doing work they care about.", "Built one decision at a time."],
            "emotion": ["This is what showing up looks like.", "The vision keeps growing."],
            "reveal": ["This is {S}.", "Meet {S}."],
            "close": ["Come see what we are building.", "Let us build it together."],
        },
        "text": {"hook": "WHAT IF?", "detail": "REAL PEOPLE", "emotion": "SHOW UP", "reveal": "{T}", "close": "BUILD WITH US"},
        "visuals": {
            "hook": "a single desk lamp lighting a notebook full of sketches, the first idea behind {V}, night",
            "detail": "a focused team collaborating in a bright modern workspace, {V}",
            "emotion": "a founder looking out over a city skyline at dawn, {V}",
            "reveal": "a striking storefront or office entrance of {V} glowing at night",
            "close": "people shaking hands in warm light, the promise of {V}",
        },
    },
    "tech": {
        "keywords": ["app", "software", "ai", "artificial intelligence", "robot", "gadget", "device", "phone", "computer",
                     "code", "coding", "saas", "platform", "website", "crypto", "blockchain", "data", "cloud", "cyber", "tech"],
        "palette": ("#060A12", "#00E5FF", "#7C4DFF"),
        "music": "technology", "voice": "male", "metaphor": "network",
        "sfx": {"hook": ["digital", "sub_boom"], "detail": ["click"], "emotion": ["whoosh"], "reveal": ["riser", "sub_boom"], "close": ["digital"]},
        "style": "sleek futuristic product photography, glowing interfaces, dark glass and neon accents",
        "lines": {
            "hook": ["The future does not knock. It loads.", "What if the hard part just got easier?"],
            "detail": ["Clean design. Quiet power.", "Made to stay out of your way."],
            "emotion": ["More time for the work that matters.", "Less noise. More flow."],
            "reveal": ["Meet {S}.", "This is {S}."],
            "close": ["See it for yourself.", "Try {S} today."],
        },
        "text": {"hook": "THE FUTURE LOADS", "detail": "QUIET POWER", "emotion": "MORE FLOW", "reveal": "{T}", "close": "SEE IT"},
        "visuals": {
            "hook": "a dark room lit only by the glow of {V}, particles of light floating",
            "detail": "macro close-up of the interface of {V}, crisp glowing details",
            "emotion": "a person working calmly with {V} at night, city lights through the window",
            "reveal": "a hero product shot of {V} floating in a dark studio with neon rim light",
            "close": "{V} on a minimal desk at sunrise, clean and calm",
        },
    },
    "space": {
        "keywords": ["space", "galaxy", "planet", "rocket", "astronaut", "stars", "moon", "mars", "universe", "cosmos", "nasa"],
        "palette": ("#03040A", "#90CAF9", "#FFAB40"),
        "music": "suspense", "voice": "male", "metaphor": "radar",
        "sfx": {"hook": ["riser"], "detail": ["whoosh"], "emotion": ["heartbeat"], "reveal": ["riser", "sub_boom"], "close": ["shimmer"]},
        "style": "awe-inspiring cinematic space imagery, deep blacks, glowing nebulae",
        "lines": {
            "hook": ["Look up. It goes on, and on, and on.", "Out there, silence has a sound."],
            "detail": ["Light that left its star long before we were born.", "Worlds turning in the dark."],
            "emotion": ["It makes our problems feel small, and our questions feel big.", "Curiosity is how we got here."],
            "reveal": ["This is {S}.", "{S}."],
            "close": ["Keep looking up.", "The journey has only begun."],
        },
        "text": {"hook": "LOOK UP", "detail": "ANCIENT LIGHT", "emotion": "STAY CURIOUS", "reveal": "{T}", "close": "KEEP LOOKING UP"},
        "visuals": {
            "hook": "a vast starfield with the Milky Way arching above {V}",
            "detail": "a glowing nebula in deep space, {V}",
            "emotion": "an astronaut silhouette gazing at {V}, Earth glowing below",
            "reveal": "an epic cinematic view of {V}, dramatic light from a distant sun",
            "close": "a rocket lifting off into a night sky full of stars, {V}",
        },
    },
    "generic": {
        "keywords": [],
        "palette": ("#080B10", "#FFB800", "#00F0FF"),
        "music": "cinematic", "voice": "male", "metaphor": "target",
        "sfx": {"hook": ["whoosh", "sub_boom"], "detail": ["whoosh"], "emotion": ["shimmer"], "reveal": ["riser", "sub_boom"], "close": ["shimmer"]},
        "style": "beautiful cinematic photography, dramatic natural light, rich colour",
        "lines": {
            "hook": ["Look closer. There is a story here.", "A story starts somewhere. This is ours."],
            "detail": ["It is in the details you almost miss.", "Small moments, carefully made."],
            "emotion": ["The kind of thing that stays with you.", "Some things you just feel."],
            "reveal": ["This is {S}.", "Meet {S}."],
            "close": ["See it for yourself.", "The story continues."],
        },
        "text": {"hook": "LOOK CLOSER", "detail": "THE DETAILS", "emotion": "FEEL IT", "reveal": "{T}", "close": "SEE IT"},
        "visuals": {
            "hook": "a striking cinematic establishing shot of {V}, dramatic light",
            "detail": "an intimate close-up revealing the details of {V}",
            "emotion": "{V} in soft golden light, atmospheric haze, emotional mood",
            "reveal": "a hero shot of {V}, centred, epic lighting",
            "close": "{V} at dusk, calm and beautiful",
        },
    },
}


def detect_theme(*texts: str) -> str:
    combined = " ".join(t for t in texts if t).lower()
    best, best_hits = "generic", 0
    for name, theme in THEMES.items():
        hits = sum(1 for kw in theme["keywords"] if re.search(r"\b" + re.escape(kw) + r"\b", combined))
        if hits > best_hits:
            best, best_hits = name, hits
    return best


def pick(options: List[str], seed: str, salt: str = "") -> str:
    if not options:
        return ""
    h = int(hashlib.sha256(f"{seed}|{salt}".encode()).hexdigest(), 16)
    return options[h % len(options)]


def subject_reference(subject: str) -> str:
    """How narration should name the subject: 'my dog Max' -> 'Max', 'a house' -> 'this house'."""
    s = (subject or "").strip()
    if not s:
        return "this"
    words = s.split()
    caps = []
    for w in reversed(words):
        if w[:1].isupper():
            caps.insert(0, w)
        else:
            break
    if caps and len(caps) < len(words):
        return " ".join(caps)
    if re.match(r"^(a|an|the|my|our|your|some)\s+", s, re.IGNORECASE):
        rest = re.sub(r"^(a|an|the|my|our|your|some)\s+", "", s, flags=re.IGNORECASE)
        return f"this {rest}" if not rest[:1].isupper() else rest
    return s


def visual_reference(subject: str) -> str:
    """How an image prompt should name the subject: 'my dog Max' -> 'a dog named Max'."""
    s = (subject or "").strip()
    m = re.match(r"^(?:my|our|your)\s+(.+?)\s+([A-Z][\w'’-]*(?:\s+[A-Z][\w'’-]*)*)$", s)
    if m:
        return f"a {m.group(1)} called {m.group(2)}"
    s = re.sub(r"^(?:my|our|your)\s+", "a ", s, flags=re.IGNORECASE)
    if s.isupper() and len(s) > 3:
        s = s.title()
    return s or "the subject"


# Abstract vector motifs the renderer can draw (see plan_adapter.SUPPORTED_METAPHORS),
# limited per theme so a house video never shows a server rack. Only shapes that draw
# no text or numbers are used: others print invented figures (e.g. '+142%', '94% EFFICIENCY').
TEXT_FREE_MOTIFS = {"door", "portal", "target", "radar", "communication", "network", "nodes", "message_flow"}
MOTIFS: Dict[str, List[tuple]] = {
    "home": [("door", "an opening door of light", "welcome and arrival"), ("portal", "a glowing doorway", "a new chapter"),
             ("radar", "ripples spreading outward", "space and room to grow"), ("target", "a warm focal halo", "the heart of the home")],
    "food": [("target", "a warm focal halo", "focus on the craft"), ("portal", "a glowing doorway", "an inviting place"),
             ("radar", "ripples spreading outward", "care layered in"), ("door", "an opening door of light", "come in")],
    "travel": [("portal", "a glowing doorway", "a new destination"), ("radar", "ripples spreading outward", "exploration"), ("door", "an opening door of light", "the journey"), ("target", "a glowing focal halo", "arrival")],
    "nature": [("target", "a glowing focal halo", "life growing"), ("radar", "ripples spreading outward", "the natural world opening up"), ("communication", "connected glowing points", "stillness and scale"), ("portal", "a glowing doorway", "attention to detail")],
    "ambition": [("portal", "a glowing doorway", "relentless progress"), ("target", "a glowing focal halo", "getting stronger"), ("radar", "ripples spreading outward", "focus"), ("door", "an opening door of light", "becoming more")],
    "fashion": [("target", "a spotlight halo", "attention"), ("portal", "a luminous frame", "presence"),
                ("radar", "ripples spreading outward", "texture and detail"), ("door", "a lit entrance", "making an entrance")],
    "car": [("portal", "a glowing doorway", "speed"), ("radar", "ripples spreading outward", "precision"), ("target", "a glowing focal halo", "focus"), ("door", "an opening door of light", "the road ahead")],
    "music": [("communication", "pulsing sound waves", "sound travelling"), ("radar", "a pulsing ring", "rhythm"),
              ("target", "a glowing focal halo", "energy building"), ("portal", "a glowing stage frame", "the moment")],
    "love_family": [("communication", "connected glowing points", "connection"), ("portal", "a glowing doorway", "a cherished memory"), ("target", "a glowing focal halo", "what matters most"), ("door", "an opening door of light", "growing together")],
    "pets": [("target", "a glowing focal halo", "attention"), ("communication", "connected glowing points", "energy"), ("portal", "a glowing doorway", "home"), ("radar", "ripples spreading outward", "companionship")],
    "business": [("target", "a glowing focal halo", "the business at work"), ("portal", "a glowing doorway", "momentum"), ("communication", "connected glowing points", "how the work gets done"), ("door", "an opening door of light", "the goal")],
    "tech": [("network", "a connected network of light", "the technology"), ("communication", "connected glowing points", "connection"), ("target", "a glowing focal halo", "building"), ("portal", "a glowing doorway", "speed")],
    "space": [("radar", "an expanding scan of the sky", "the unknown"), ("portal", "a glowing portal", "a far-off world"),
              ("communication", "signals across distance", "reaching out"), ("target", "a distant bright point", "a destination")],
    "generic": [("target", "a glowing focal halo", "focus"), ("portal", "a glowing doorway", "discovery"), ("radar", "ripples spreading outward", "momentum"), ("door", "an opening door of light", "the story opening up")],
}
