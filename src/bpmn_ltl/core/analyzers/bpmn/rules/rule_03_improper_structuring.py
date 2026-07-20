"""
BPMN Rule 3: Improper Structuring.

Syntactic / well-formedness checks on the BPMN graph:
- Missing Flow         : task without incoming or outgoing sequence flow.
- Gateway Violation    : gateway that neither splits nor joins (in<2 and out<2).
- Event Mismatch       : start event with incoming, or end event with outgoing.
- Cross-Pool Flow      : sequence flow crossing a pool boundary.
- Invalid Message Flow : message flow within a single pool.

Formulas (corrected, see hasil_temuan.md):
    □(isTask → (hasIncoming ∧ hasOutgoing))
    □(isSplitGateway → outgoingCount ≥ 2)
    □(isStartEvent → ¬hasIncoming) ∧ □(isEndEvent → ¬hasOutgoing)
    □(sequenceFlow → samePool(src, tgt))
    □(messageFlow → differentPool(src, tgt))

Most of this is BPMN-only structure that disappears on conversion to PNML, so
this rule is the main driver of the BPMN✗ / PNML✓ quadrant.
"""

from typing import List
import logging

from bpmn_ltl.core.models import BpmnGraph, ValidationError, ErrorType, ErrorSeverity
from bpmn_ltl.core.models.bpmn import GatewayRole
from .base_rule import BaseBpmnRule

logger = logging.getLogger(__name__)


class BpmnImproperStructuringRule(BaseBpmnRule):
    def get_rule_name(self) -> str:
        return "Improper Structuring Deadlock"

    def get_formula(self) -> str:
        return (
            "□(isTask → (hasIncoming ∧ hasOutgoing)) ∧ "
            "□(isSplitGateway → outgoingCount ≥ 2) ∧ "
            "□(isStartEvent → ¬hasIncoming) ∧ □(isEndEvent → ¬hasOutgoing) ∧ "
            "□(sequenceFlow → samePool(src,tgt)) ∧ □(messageFlow → differentPool(src,tgt))"
        )

    def analyze(self, graph: BpmnGraph) -> List[ValidationError]:
        errors: List[ValidationError] = []
        errors += self._missing_flow(graph)
        errors += self._gateway_violation(graph)
        errors += self._event_mismatch(graph)
        errors += self._cross_pool_flow(graph)
        errors += self._invalid_message_flow(graph)
        logger.info(f"BPMN Improper Structuring found {len(errors)} error(s)")
        return errors

    def _err(self, sub, eid, name, desc, severity=ErrorSeverity.CRITICAL, affected=None):
        return ValidationError(
            error_type=ErrorType.IMPROPER_STRUCTURING_DEADLOCK,
            description=desc,
            element_type="element",
            element_name=name,
            element_id=eid,
            diagram_id=f"ImproperStructuring_{sub.replace(' ', '')}_{eid[:8]}",
            affected_elements=affected or [eid],
            rule_formula=self.formula,
            severity=severity,
            metadata={"sub_type": sub, "representation": "bpmn"},
        )

    def _missing_flow(self, graph: BpmnGraph) -> List[ValidationError]:
        out = []
        for t in graph.tasks():
            if not t.has_incoming or not t.has_outgoing:
                out.append(self._err(
                    "Missing Flow", t.id, t.name or "task",
                    f"Improper Structuring (Missing Flow): task {t.id} tidak memiliki "
                    f"{'incoming' if not t.has_incoming else 'outgoing'} sequence flow."))
        return out

    def _gateway_violation(self, graph: BpmnGraph) -> List[ValidationError]:
        out = []
        for g in graph.gateways():
            if graph.gateway_role(g.id) == GatewayRole.PASSTHROUGH:
                out.append(self._err(
                    "Gateway Violation", g.id, g.name or "gateway",
                    f"Improper Structuring (Gateway Violation): gateway {g.id} memiliki "
                    f"{graph.in_degree(g.id)} masuk / {graph.out_degree(g.id)} keluar — gateway "
                    f"harus menjadi split (≥2 keluar) atau join (≥2 masuk)."))
        return out

    def _event_mismatch(self, graph: BpmnGraph) -> List[ValidationError]:
        out = []
        for s in graph.start_events():
            if s.has_incoming:
                out.append(self._err(
                    "Event Mismatch", s.id, s.name or "startEvent",
                    f"Improper Structuring (Event Mismatch): start event {s.id} memiliki "
                    f"incoming flow (seharusnya tidak ada)."))
        for e in graph.end_events():
            if e.has_outgoing:
                out.append(self._err(
                    "Event Mismatch", e.id, e.name or "endEvent",
                    f"Improper Structuring (Event Mismatch): end event {e.id} memiliki "
                    f"outgoing flow (seharusnya tidak ada)."))
        return out

    def _cross_pool_flow(self, graph: BpmnGraph) -> List[ValidationError]:
        out = []
        for f in graph.sequence_flows():
            if f.source and f.target and not graph.same_pool(f.source, f.target):
                out.append(self._err(
                    "Cross-Pool Flow", f.id, "sequenceFlow",
                    f"Improper Structuring (Cross-Pool Flow): sequence flow {f.id} melewati "
                    f"batas pool ({f.source} → {f.target}).",
                    affected=[f.id, f.source, f.target]))
        return out

    def _invalid_message_flow(self, graph: BpmnGraph) -> List[ValidationError]:
        out = []
        for f in graph.message_flows():
            if f.source and f.target and graph.same_pool(f.source, f.target):
                out.append(self._err(
                    "Invalid Message Flow", f.id, "messageFlow",
                    f"Improper Structuring (Invalid Message Flow): message flow {f.id} berada "
                    f"dalam satu pool ({f.source} → {f.target}); seharusnya antar-pool.",
                    affected=[f.id, f.source, f.target]))
        return out
