from typing import List, Dict, Any

METAPHOR_MAP = {
    "door": ["door", "entry", "open", "pass", "entrance", "access", "login", "auth", "gateway"],
    "shield": ["firewall", "protect", "defense", "secure", "shield", "safe", "guard", "crypto"],
    "server": ["server", "cloud", "host", "datacenter", "backend", "system", "infrastructure"],
    "packets": ["packet", "data", "send", "receive", "traffic", "network", "stream", "flow"],
    "terminal": ["hack", "code", "command", "script", "terminal", "console", "dev", "python"],
    "target": ["scan", "target", "port", "find", "recon", "detect", "audit", "identify"],
    "coins": ["money", "cost", "revenue", "grow", "profit", "value", "scale", "business"],
    "chains": ["blockchain", "chain", "link", "connect", "integrate", "pipeline", "distributed"]
}


class CreativeDirector:
    """Engine for metaphor discovery, beat sheet design and narrative pacing."""

    @staticmethod
    def detect_metaphor(text: str) -> str:
        text_lower = text.lower()
        for meta, keywords in METAPHOR_MAP.items():
            if any(kw in text_lower for kw in keywords):
                return meta
        return "terminal"

    @staticmethod
    def generate_beat_sheet(topic: str) -> List[Dict[str, Any]]:
        """Generates a 5-beat viral educational narrative structure."""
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
                "narration": "Every system relies on structured protocols. When you knock on the door, it either admits or denies you.",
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
