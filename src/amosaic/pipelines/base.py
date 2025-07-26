# pipelines/base.py
from abc import ABC, abstractmethod


class Pipeline(ABC):
    """Abstract pipeline: tie together planner, orchestrator, registry."""

    @abstractmethod
    def run(self, user_input: str) -> dict:
        pass

    @abstractmethod
    def evaluate(self, results: list):
        """Compute task‑specific metrics."""
        pass
