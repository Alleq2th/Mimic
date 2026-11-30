from abc import ABC, abstractmethod
from typing import Dict, Any


class MotionEngine(ABC):
    @abstractmethod
    def render_metaphor(self, metaphor_name: str, progress: float, context: Dict[str, Any]) -> Any:
        pass
