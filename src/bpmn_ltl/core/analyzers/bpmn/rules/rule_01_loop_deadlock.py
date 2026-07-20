"""
BPMN Rule 1: Loop Deadlock.

Detects cycles in the BPMN graph that cannot reach an end event:
- Infinite Loop   : the cycle has no sequence flow leaving it (no exit edge).
- Missing Exit    : the cycle has exit edges but none reaches an end event.
  (Both surface here as "cycle cannot reach a final state".)

Formula (corrected, see hasil_temuan.md):
    □(inLoop → ♢(¬loopCondition ∨ exitPath)) ∧ □(inLoop → ♢endEvent)
"""

from typing import List
import logging

from bpmn_ltl.core.models import BpmnGraph, ValidationError, ErrorType, ErrorSeverity
from .base_rule import BaseBpmnRule

logger = logging.getLogger(__name__)


class BpmnLoopDeadlockRule(BaseBpmnRule):
    def get_rule_name(self) -> str:
        return "Loop Deadlock"

    def get_formula(self) -> str:
        return "□(inLoop → ♢(¬loopCondition ∨ exitPath)) ∧ □(inLoop → ♢endEvent)"

    def analyze(self, graph: BpmnGraph) -> List[ValidationError]:
        errors: List[ValidationError] = []

        for cycle in graph.find_cycles():
            node_set = set(cycle[:-1]) if len(cycle) > 1 else set(cycle)

            has_exit_edge = False       # some flow leaves the cycle
            exit_reaches_end = False     # an exit eventually reaches an end event
            for nid in node_set:
                for succ in graph.successors(nid):
                    if succ.id not in node_set:
                        has_exit_edge = True
                        if graph.can_reach_end(succ.id, blocked=node_set):
                            exit_reaches_end = True
                            break
                if exit_reaches_end:
                    break

            if exit_reaches_end:
                continue  # healthy loop — a final state is reachable

            sub = "Missing Exit" if has_exit_edge else "Infinite Loop"
            errors.append(self._error(cycle, node_set, sub, has_exit_edge))

        logger.info(f"BPMN Loop Deadlock found {len(errors)} error(s)")
        return errors

    def _error(self, cycle, node_set, sub: str, has_exit_edge: bool) -> ValidationError:
        primary = cycle[0]
        return ValidationError(
            error_type=ErrorType.LOOP_DEADLOCK,
            description=(
                f"Loop Deadlock ({sub}): ditemukan siklus berisi {len(node_set)} elemen yang "
                f"tidak dapat mencapai end event. "
                + ("Tidak ada jalur keluar dari siklus." if not has_exit_edge
                   else "Ada jalur keluar tetapi tidak menuju end event.")
            ),
            element_type="loop",
            element_name=sub,
            element_id=primary,
            diagram_id=f"LoopDeadlock_{primary[:8]}",
            affected_elements=list(node_set),
            rule_formula=self.formula,
            severity=ErrorSeverity.CRITICAL,
            metadata={
                "sub_type": sub,
                "cycle_path": cycle,
                "cycle_length": len(node_set),
                "has_exit_edge": has_exit_edge,
                "representation": "bpmn",
            },
        )
