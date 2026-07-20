"""
Core Models Package

Exports:
- PetriNet models (Place, Transition, Arc, Marking, PetriNet) — from PNML
- BPMN graph models (BpmnGraph, BpmnElement, Flow, Pool) — from BPMN-JSON
- Analysis result models (ValidationError, AnalysisResult, ErrorType, ErrorSeverity)
- Analysis log models (AnalysisLog)
"""

from .petrinet import Place, Transition, Arc, ArcType, Marking, PetriNet
from .bpmn import (
    BpmnGraph,
    BpmnElement,
    Flow,
    Pool,
    ElementType,
    GatewaySubType,
    FlowType,
    GatewayRole,
)
from .analysis_results import ValidationError, AnalysisResult, ErrorType, ErrorSeverity
from .analysis_log import AnalysisLog

__all__ = [
    # PetriNet (PNML) Elements
    "Place",
    "Transition",
    "Arc",
    "ArcType",
    "Marking",
    "PetriNet",

    # BPMN (JSON) graph
    "BpmnGraph",
    "BpmnElement",
    "Flow",
    "Pool",
    "ElementType",
    "GatewaySubType",
    "FlowType",
    "GatewayRole",

    # Analysis Results
    "ValidationError",
    "AnalysisResult",
    "ErrorType",
    "ErrorSeverity",

    # Logging
    "AnalysisLog",
]
