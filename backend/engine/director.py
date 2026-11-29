import re
from typing import List, Dict, Any

METAPHOR_MAP = {
    "door": ["door", "entry", "open", "pass", "entrance", "access"],
    "shield": ["firewall", "protect", "defense", "secure", "shield", "safe"],
    "server": ["server", "cloud", "host", "datacenter", "backend", "system"],
    "packets": ["packet", "data", "send", "receive", "traffic", "network"],
    "terminal": ["hack", "code", "command", "script", "terminal", "console"],
    "target": ["scan", "target", "port", "find", "recon", "detect"],
    "coins": ["money", "cost", "revenue", "grow", "profit", "value"],
    "chains": ["blockchain", "chain", "link", "connect", "integrate"]
}

def detect_metaphor(text: str) -> str:
    text_lower = text.lower()
    for meta, keywords in METAPHOR_MAP.items():
        if any(kw in text_lower for kw in keywords):
            return meta
    return "terminal"

def build_script_from_topic(topic: str) -> List[Dict[str, Any]]:
    """Builds a 5-beat viral educational storyboard if none supplied."""
    return [
        {
            "id": 1,
            "badge": "DAY 1 FROM ZERO",
            "title": f"Mastering {topic}",
            "narration": f"Here is how you master {topic} starting from zero with zero fluff.",
            "metaphor": "terminal",
            "keyphrase": "FOUNDATION ZERO"
        },
        {
            "id": 2,
            "badge": "THE CORE ENGINE",
            "title": "How it actually works",
            "narration": f"Every system relies on structured protocols. When you knock on the door, it either admits or denies you.",
            "metaphor": "door",
            "keyphrase": "REQUEST FLOW"
        },
        {
            "id": 3,
            "badge": "COMMON PITFALL",
            "title": "The Big Misconception",
            "narration": "Most beginners build blind defenses instead of inspecting where the real traffic actually flows.",
            "metaphor": "shield",
            "keyphrase": "INSPECT PACKETS"
        },
        {
            "id": 4,
            "badge": "EXECUTION PLAYBOOK",
            "title": "The Step-by-Step Rule",
            "narration": "Run automated checks first. Identify your active ports, log the anomalies, and automate your alerts.",
            "metaphor": "target",
            "keyphrase": "SCAN & MONITOR"
        },
        {
            "id": 5,
            "badge": "NEXT ACTION",
            "title": "Level Up Tomorrow",
            "narration": "Tap follow for Day 2 where we take this architecture and deploy it live.",
            "metaphor": "server",
            "keyphrase": "FOLLOW FOR DAY 2"
        }
    ]
