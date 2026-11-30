from typing import Dict, Any, List

AVAILABLE_METAPHORS: List[str] = [
    "network", "door", "ports", "shield", "firewall",
    "terminal", "target", "server", "packets", "coins", "chains"
]


class MetaphorCatalog:
    @staticmethod
    def list_metaphors() -> List[str]:
        return AVAILABLE_METAPHORS
