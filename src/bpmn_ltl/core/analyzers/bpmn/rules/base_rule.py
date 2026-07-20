"""
Base class for BPMN-JSON LTL rules.

BPMN-side counterpart of ``bpmn_ltl.core.analyzers.petrinet.rules.base_rule.BaseRule``.
Rules consume a ``BpmnGraph`` and return ``List[ValidationError]`` so their
output is directly comparable with the PetriNet rules.
"""

from abc import ABC, abstractmethod
from typing import List

from bpmn_ltl.core.models import BpmnGraph, ValidationError


class BaseBpmnRule(ABC):
    """Abstract base for all BPMN-graph LTL rules."""

    def __init__(self):
        self.rule_name = self.get_rule_name()
        self.formula = self.get_formula()

    @abstractmethod
    def analyze(self, graph: BpmnGraph) -> List[ValidationError]:
        """Analyze a BpmnGraph and return validation errors (empty if clean)."""
        ...

    @abstractmethod
    def get_rule_name(self) -> str:
        ...

    @abstractmethod
    def get_formula(self) -> str:
        ...

    def __repr__(self) -> str:
        return f"BpmnRule[{self.rule_name}]"
