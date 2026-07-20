"""
BPMN-JSON LTL Rules Package (scaffold).

Same 4 defect classes as the PetriNet rules, but operating on a ``BpmnGraph``.
Logic is implemented per the corresponding PRD.
"""

from .base_rule import BaseBpmnRule
from .rule_01_loop_deadlock import BpmnLoopDeadlockRule
from .rule_02_resource_deadlock import BpmnResourceDeadlockRule
from .rule_03_improper_structuring import BpmnImproperStructuringRule
from .rule_04_conditional_livelock import BpmnConditionalLivelockRule

__all__ = [
    "BaseBpmnRule",
    "BpmnLoopDeadlockRule",
    "BpmnResourceDeadlockRule",
    "BpmnImproperStructuringRule",
    "BpmnConditionalLivelockRule",
]
