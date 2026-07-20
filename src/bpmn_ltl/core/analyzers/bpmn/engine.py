"""
BPMN LTL Engine (skeleton).

BPMN-side counterpart of ``bpmn_ltl.core.analyzers.petrinet.engine.LTLAnalysisEngine``.
Runs the 4 BPMN rules over a ``BpmnGraph`` and aggregates an ``AnalysisResult``
with the same shape, so its verdict can be cross-validated against the PetriNet
verdict (see ``bpmn_ltl.core.comparison``).
"""

from typing import List
from datetime import datetime
import logging
import uuid

from bpmn_ltl.core.models import BpmnGraph, AnalysisResult, ValidationError
from .rules import (
    BpmnLoopDeadlockRule,
    BpmnResourceDeadlockRule,
    BpmnImproperStructuringRule,
    BpmnConditionalLivelockRule,
)

logger = logging.getLogger(__name__)


class BpmnLTLEngine:
    """Orchestrates the 4 BPMN-graph LTL rules."""

    def __init__(self):
        self.rules = [
            BpmnLoopDeadlockRule(),
            BpmnResourceDeadlockRule(),
            BpmnImproperStructuringRule(),
            BpmnConditionalLivelockRule(),
        ]
        logger.info(f"BPMN LTL Engine initialized with {len(self.rules)} rules")

    def analyze(self, graph: BpmnGraph) -> AnalysisResult:
        """Run all BPMN rules and aggregate into an AnalysisResult (same shape
        as the PetriNet engine, so verdicts are directly comparable)."""
        analysis_id = str(uuid.uuid4())
        timestamp = datetime.now()
        logger.info(f"Starting BPMN LTL analysis [ID: {analysis_id}] on model: {graph.model_id}")

        all_errors: List[ValidationError] = []
        for rule in self.rules:
            try:
                errors = rule.analyze(graph)
                all_errors.extend(errors)
                logger.info(f"BPMN rule '{rule.rule_name}': {len(errors)} error(s)")
            except Exception as e:
                logger.error(f"Error running BPMN rule '{rule.rule_name}': {e}", exc_info=True)

        result = AnalysisResult(
            analysis_id=analysis_id,
            timestamp=timestamp,
            petri_net_id=graph.model_id,
            errors=all_errors,
            metadata={
                "representation": "bpmn",
                "model_id": graph.model_id,
                "model_name": graph.name,
                "element_count": len(graph.elements),
                "flow_count": len(graph.flows),
                "gateway_count": len(graph.gateways()),
                "rules_executed": len(self.rules),
            },
        )

        logger.info(f"BPMN analysis complete [ID: {analysis_id}] — {len(all_errors)} error(s), "
                    f"is_safe={result.is_safe}")
        return result

    def get_available_rules(self) -> List[str]:
        return [rule.rule_name for rule in self.rules]
