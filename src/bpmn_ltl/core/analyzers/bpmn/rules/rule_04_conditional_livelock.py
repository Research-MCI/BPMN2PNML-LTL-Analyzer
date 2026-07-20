"""
BPMN Rule 4: Conditional Livelock.

Detects a gateway connected directly to another gateway with no task/event
between them — one of the 12 problematic combinations.

Formula (corrected, see hasil_temuan.md):
    G((Join ∧ X(Split) ∧ ¬(Join U Task)) → F(Final))

On the BPMN graph "X(Split) without a Task in between" reduces to: a gateway
whose direct sequence-flow successor is itself a gateway.
"""

from typing import List
import logging

from bpmn_ltl.core.models import BpmnGraph, ValidationError, ErrorType, ErrorSeverity
from .base_rule import BaseBpmnRule

logger = logging.getLogger(__name__)

# Same 12 problematic ordered pairs as the PetriNet rule (forward direction).
PROBLEMATIC_PAIRS = [
    ("ParallelFork", "ParallelFork"),            # 1
    ("ParallelFork", "ExclusiveDecision"),       # 2
    ("ParallelJoin", "ParallelFork"),            # 3
    ("ParallelJoin", "ParallelJoin"),            # 4
    ("ParallelJoin", "ExclusiveDecision"),       # 5
    ("ParallelJoin", "ExclusiveMerge"),          # 6
    ("ExclusiveDecision", "ParallelFork"),       # 7
    ("ExclusiveDecision", "ExclusiveDecision"),  # 8
    ("ExclusiveMerge", "ParallelFork"),          # 9
    ("ExclusiveMerge", "ParallelJoin"),          # 10
    ("ExclusiveMerge", "ExclusiveDecision"),     # 11
    ("ExclusiveMerge", "ExclusiveMerge"),        # 12
]


class BpmnConditionalLivelockRule(BaseBpmnRule):
    def get_rule_name(self) -> str:
        return "Conditional Livelock"

    def get_formula(self) -> str:
        return "G((Join ∧ X(Split) ∧ ¬(Join U Task)) → F(Final))"

    def analyze(self, graph: BpmnGraph) -> List[ValidationError]:
        errors: List[ValidationError] = []
        seen = set()

        for gw in graph.gateways():
            type1 = graph.classify_gateway(gw.id)
            if type1 in ("IntermediateEvent", "Mixed", "Unknown"):
                continue
            for succ in graph.successors(gw.id):
                if not succ.is_gateway:
                    continue
                type2 = graph.classify_gateway(succ.id)
                if type2 in ("IntermediateEvent", "Mixed", "Unknown"):
                    continue
                pair = (gw.id, succ.id)
                if pair in seen:
                    continue
                seen.add(pair)
                if (type1, type2) in PROBLEMATIC_PAIRS:
                    errors.append(self._error(gw, succ, type1, type2))

        logger.info(f"BPMN Conditional Livelock found {len(errors)} error(s)")
        return errors

    def _error(self, gw1, gw2, type1: str, type2: str) -> ValidationError:
        pattern_no = PROBLEMATIC_PAIRS.index((type1, type2)) + 1
        return ValidationError(
            error_type=ErrorType.CONDITIONAL_LIVELOCK,
            description=(
                f"Conditional Livelock: gateway {type1} ({gw1.id}) langsung terhubung ke "
                f"gateway {type2} ({gw2.id}) tanpa task/event di antaranya — pola problematik "
                f"#{pattern_no} dari 12. Proses dapat berpindah state tanpa progress menuju Final."
            ),
            element_type="gateway",
            element_name=f"{type1} + {type2}",
            element_id=gw1.id,
            diagram_id=f"Livelock_{gw1.id[:8]}",
            affected_elements=[gw1.id, gw2.id],
            rule_formula=self.formula,
            severity=ErrorSeverity.WARNING,
            metadata={
                "gateway1_type": type1,
                "gateway2_type": type2,
                "gateway1_id": gw1.id,
                "gateway2_id": gw2.id,
                "pattern_number": pattern_no,
                "representation": "bpmn",
            },
        )
