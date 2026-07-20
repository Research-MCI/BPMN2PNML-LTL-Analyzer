"""
BPMN domain enums.

These mirror the vocabulary used by the BPMN-JSON parser output
(see ``dataset/**/*.json`` produced by the Multi-Format Parser), where each
flow object carries a ``type`` and a ``subType``.
"""

from enum import Enum


class ElementType(str, Enum):
    """High-level ``type`` of a BPMN flow object (from JSON ``type``)."""
    START_EVENT = "startEvent"
    END_EVENT = "endEvent"
    INTERMEDIATE_EVENT = "intermediateEvent"
    TASK = "task"
    SUBPROCESS = "subprocess"
    GATEWAY = "gateway"


class GatewaySubType(str, Enum):
    """``subType`` of a gateway flow object (from JSON ``subType``)."""
    EXCLUSIVE = "exclusiveGateway"      # XOR
    PARALLEL = "parallelGateway"        # AND
    INCLUSIVE = "inclusiveGateway"      # OR
    EVENT_BASED = "eventBasedGateway"
    COMPLEX = "complexGateway"


class FlowType(str, Enum):
    """Connector type (from JSON ``connector`` buckets)."""
    SEQUENCE = "sequenceFlow"
    MESSAGE = "messageFlow"
    ASSOCIATION = "association"


class GatewayRole(str, Enum):
    """
    Structural role of a gateway, derived from its incoming/outgoing degree.

    Used by the BPMN-side rules to mirror the PetriNet ``_classify_gateway``
    vocabulary (ExclusiveDecision / ExclusiveMerge / ParallelFork / ParallelJoin).
    """
    SPLIT = "split"      # 1 incoming, >= 2 outgoing
    JOIN = "join"        # >= 2 incoming, 1 outgoing
    MIXED = "mixed"      # >= 2 incoming AND >= 2 outgoing (Invalid Path Mismatch)
    PASSTHROUGH = "passthrough"  # 1 incoming, 1 outgoing
