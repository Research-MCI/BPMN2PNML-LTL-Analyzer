"""
Analyzers Package

Provides LTL analysis engines and rules for two source representations:

- ``petrinet``: analysis over a PetriNet (parsed from PNML converter output).
- ``bpmn``:     analysis over a BpmnGraph (parsed from BPMN-JSON parser output).

Both engines emit the same ``AnalysisResult`` shape so their verdicts can be
cross-validated (see ``bpmn_ltl.core.comparison``).

Back-compat: ``LTLAnalysisEngine`` and the PetriNet rule classes remain
importable directly from ``bpmn_ltl.core.analyzers``.
"""

from .petrinet.engine import LTLAnalysisEngine
from .petrinet.marking_tracker import MarkingTracker
from .petrinet.rules import (
    BaseRule,
    LoopDeadlockRule,
    ResourceDeadlockRule,
    ImproperStructuringDeadlockRule,
    ConditionalLivelockRule,
)

# BPMN-JSON engine (scaffold/stub — implemented per PRD).
from .bpmn.engine import BpmnLTLEngine

__all__ = [
    # PetriNet (PNML) analysis
    "LTLAnalysisEngine",
    "MarkingTracker",
    "BaseRule",
    "LoopDeadlockRule",
    "ResourceDeadlockRule",
    "ImproperStructuringDeadlockRule",
    "ConditionalLivelockRule",
    # BPMN-JSON analysis
    "BpmnLTLEngine",
]
