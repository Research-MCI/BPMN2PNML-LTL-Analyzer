"""
Core Models Package
Contains all data models for BPMN and Petri Net
"""

# BPMN Models (now JSON Model)
from .json_model import (
    BPMNElementType,
    GatewayDirection,
    EventType,
    BPMNElement,
    StartEvent,
    EndEvent,
    IntermediateEvent,
    Task,
    SubProcess,
    Gateway,
    ParallelGateway,
    ExclusiveGateway,
    InclusiveGateway,
    SequenceFlow,
    BPMNDiagram
)

# Petri Net Models
from .petri_net_model import (
    Place,
    Transition,
    Arc,
    Marking,
    PetriNet
)

# Transformation Rules
from .transformation_rules import (
    TransformationPattern,
    TRANSFORMATION_RULES,
    NAMING_CONVENTIONS,
    ELEMENT_TYPE_MAP,
    GATEWAY_DIRECTION_MAP,
    VALIDATION_RULES,
    EXPORT_FORMATS,
    PNML_CONSTANTS,
    get_transformation_rule,
    get_all_rules,
    get_rules_by_pattern,
    get_rule_summary,
    validate_transformation
)

__all__ = [
    # ========== BPMN Models ==========
    # Enums
    'BPMNElementType',
    'GatewayDirection',
    'EventType',
    
    # Elements
    'BPMNElement',
    'StartEvent',
    'EndEvent',
    'IntermediateEvent',
    'Task',
    'SubProcess',
    'Gateway',
    'ParallelGateway',
    'ExclusiveGateway',
    'InclusiveGateway',
    'SequenceFlow',
    
    # Diagram
    'BPMNDiagram',
    
    # ========== Petri Net Models ==========
    'Place',
    'Transition',
    'Arc',
    'Marking',
    'PetriNet',
    
    # ========== Transformation Rules ==========
    'TransformationPattern',
    'TRANSFORMATION_RULES',
    'NAMING_CONVENTIONS',
    'ELEMENT_TYPE_MAP',
    'GATEWAY_DIRECTION_MAP',
    'VALIDATION_RULES',
    'EXPORT_FORMATS',
    'PNML_CONSTANTS',
    'get_transformation_rule',
    'get_all_rules',
    'get_rules_by_pattern',
    'get_rule_summary',
    'validate_transformation',
]

# Version info
__version__ = '1.0.0'
__author__ = 'Wadagraprana'
__date__ = '2025-01-03'