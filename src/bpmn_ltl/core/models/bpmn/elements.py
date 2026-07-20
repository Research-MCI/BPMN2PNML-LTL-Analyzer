"""
BPMN domain elements (skeleton).

Lightweight dataclasses that mirror one entry of the BPMN-JSON parser output.
They intentionally only capture the fields the LTL rules need; positional /
rendering data (``position``, ``waypoints``, ``bounds``) is dropped.

NOTE: This is structural scaffolding for the cross-validation feature. The
parsing logic that fills these from raw JSON lives in
``bpmn_ltl.core.parsers.bpmn_parser`` and is implemented per PRD.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from .enums import ElementType, GatewaySubType, FlowType


@dataclass
class BpmnElement:
    """A BPMN flow object (event, task, subprocess, or gateway)."""
    id: str
    type: ElementType
    sub_type: Optional[str] = None          # raw subType string (e.g. "parallelGateway")
    name: Optional[str] = None
    incoming: List[str] = field(default_factory=list)   # incoming flow ids
    outgoing: List[str] = field(default_factory=list)   # outgoing flow ids
    pool_process_ref: Optional[str] = None  # properties.pool_processRef
    lane_id: Optional[str] = None

    @property
    def has_incoming(self) -> bool:
        return len(self.incoming) > 0

    @property
    def has_outgoing(self) -> bool:
        return len(self.outgoing) > 0

    @property
    def is_gateway(self) -> bool:
        return self.type == ElementType.GATEWAY

    @property
    def is_task(self) -> bool:
        return self.type in (ElementType.TASK, ElementType.SUBPROCESS)


@dataclass
class Flow:
    """A connector (sequence flow, message flow, or association)."""
    id: str
    flow_type: FlowType
    source: Optional[str] = None    # source element id (resolved from incoming/outgoing)
    target: Optional[str] = None    # target element id
    name: Optional[str] = None
    pool_process_ref: Optional[str] = None


@dataclass
class Pool:
    """A participant / pool (swimlane container)."""
    id: str
    process_ref: Optional[str] = None
    name: Optional[str] = None
    lane_ids: List[str] = field(default_factory=list)
