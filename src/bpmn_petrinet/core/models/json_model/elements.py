"""
JSON Model Elements
Model untuk semua elemen BPMN yang diparsing dari JSON MongoDB (BPMN-MultiFormat-Parser).

Skema JSON:
  - flowObjects.startEvent, endEvent, intermediateEvent, gateway, task, subprocess
  - connector.sequenceFlows

Setiap elemen memiliki:
  - id, name, type, subType
  - incoming: [flow_id, ...]   (list ID sequence flow yang masuk)
  - outgoing: [flow_id, ...]   (list ID sequence flow yang keluar)
  - position.bounds: {x, y, width, height}
  - properties: {pool_processRef, lane_id, label}
"""
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

from .enums import BPMNElementType, GatewayDirection, EventType


# ===========================================================================
# BASE CLASS
# ===========================================================================

@dataclass
class BPMNElement:
    """
    Base class untuk semua elemen BPMN yang di-parse dari JSON MongoDB.

    Attributes:
        id          : ID unik elemen
        name        : Nama elemen
        element_type: BPMNElementType enum
        sub_type    : subType string dari JSON (e.g. "exclusiveGateway")
        incoming    : List ID sequence flow yang masuk ke elemen ini
        outgoing    : List ID sequence flow yang keluar dari elemen ini
        position    : Dict bounds {x, y, width, height} (dari position.bounds JSON)
        properties  : Dict properties {pool_processRef, lane_id, label}
    """
    id: str
    name: str
    element_type: BPMNElementType
    sub_type: str = ""
    incoming: List[str] = field(default_factory=list)
    outgoing: List[str] = field(default_factory=list)
    position: Dict[str, float] = field(default_factory=lambda: {"x": 0, "y": 0, "width": 0, "height": 0})
    properties: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.id:
            raise ValueError("Element ID cannot be empty")

    # ------------------------------------------------------------------
    # Convenience accessors untuk position
    # ------------------------------------------------------------------

    @property
    def x(self) -> float:
        return self.position.get("x", 0)

    @property
    def y(self) -> float:
        return self.position.get("y", 0)

    @property
    def width(self) -> float:
        return self.position.get("width", 0)

    @property
    def height(self) -> float:
        return self.position.get("height", 0)

    # ------------------------------------------------------------------
    # Flow helpers
    # ------------------------------------------------------------------

    def get_incoming_count(self) -> int:
        return len(self.incoming)

    def get_outgoing_count(self) -> int:
        return len(self.outgoing)

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "element_type": self.element_type.value,
            "sub_type": self.sub_type,
            "incoming": self.incoming,
            "outgoing": self.outgoing,
            "position": self.position,
            "properties": self.properties,
        }

    def __repr__(self):
        return f"{self.__class__.__name__}(id={self.id}, name={self.name})"

    # ------------------------------------------------------------------
    # Static helpers untuk parse dari JSON dict
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_position(raw: Dict) -> Dict[str, float]:
        """
        Ambil bounds dari raw JSON element.
        JSON format: position.bounds = {x, y, width, height}
        """
        pos = raw.get("position") or {}
        bounds = pos.get("bounds") or {}
        return {
            "x": float(bounds.get("x", 0)),
            "y": float(bounds.get("y", 0)),
            "width": float(bounds.get("width", 0)),
            "height": float(bounds.get("height", 0)),
        }

    @staticmethod
    def _parse_properties(raw: Dict) -> Dict[str, Any]:
        return raw.get("properties") or {}


# ===========================================================================
# START EVENT
# ===========================================================================

@dataclass
class StartEvent(BPMNElement):
    """Start Event - Rule #1"""
    event_type: EventType = EventType.NONE

    def __init__(self, id: str, name: str = "", sub_type: str = "none",
                 event_type: EventType = EventType.NONE, **kwargs):
        self.event_type = event_type
        super().__init__(
            id=id,
            name=name or f"Start_{id}",
            element_type=BPMNElementType.START_EVENT,
            sub_type=sub_type,
            **kwargs
        )

    @classmethod
    def from_json(cls, raw: Dict) -> "StartEvent":
        """Parse StartEvent dari raw JSON dict (dari MongoDB flowObjects.startEvent[])"""
        return cls(
            id=raw["id"],
            name=raw.get("name", ""),
            sub_type=raw.get("subType", "none"),
            event_type=EventType.NONE,
            incoming=list(raw.get("incoming", [])),
            outgoing=list(raw.get("outgoing", [])),
            position=BPMNElement._parse_position(raw),
            properties=BPMNElement._parse_properties(raw),
        )

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data["event_type"] = self.event_type.value
        return data


# ===========================================================================
# END EVENT
# ===========================================================================

@dataclass
class EndEvent(BPMNElement):
    """End Event - Rule #2"""
    event_type: EventType = EventType.NONE

    def __init__(self, id: str, name: str = "", sub_type: str = "none",
                 event_type: EventType = EventType.NONE, **kwargs):
        self.event_type = event_type
        super().__init__(
            id=id,
            name=name or f"End_{id}",
            element_type=BPMNElementType.END_EVENT,
            sub_type=sub_type,
            **kwargs
        )

    @classmethod
    def from_json(cls, raw: Dict) -> "EndEvent":
        """Parse EndEvent dari raw JSON dict"""
        return cls(
            id=raw["id"],
            name=raw.get("name", ""),
            sub_type=raw.get("subType", "none"),
            event_type=EventType.NONE,
            incoming=list(raw.get("incoming", [])),
            outgoing=list(raw.get("outgoing", [])),
            position=BPMNElement._parse_position(raw),
            properties=BPMNElement._parse_properties(raw),
        )

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data["event_type"] = self.event_type.value
        return data


# ===========================================================================
# INTERMEDIATE EVENT
# ===========================================================================

@dataclass
class IntermediateEvent(BPMNElement):
    """
    Intermediate Event (Catch/Throw) - Rule #4.
    type dari JSON bisa: "intermediateThrowEvent" atau "intermediateCatchEvent"
    """
    event_type: EventType = EventType.NONE
    is_throwing: bool = False

    def __init__(self, id: str, name: str = "", sub_type: str = "none",
                 event_type: EventType = EventType.NONE,
                 is_throwing: bool = False, **kwargs):
        self.event_type = event_type
        self.is_throwing = is_throwing

        element_type = (
            BPMNElementType.INTERMEDIATE_THROW_EVENT if is_throwing
            else BPMNElementType.INTERMEDIATE_CATCH_EVENT
        )

        super().__init__(
            id=id,
            name=name or f"IntermediateEvent_{id}",
            element_type=element_type,
            sub_type=sub_type,
            **kwargs
        )

    @classmethod
    def from_json(cls, raw: Dict) -> "IntermediateEvent":
        """Parse IntermediateEvent dari raw JSON dict"""
        raw_type = raw.get("type", "")
        is_throwing = "throw" in raw_type.lower()
        return cls(
            id=raw["id"],
            name=raw.get("name", ""),
            sub_type=raw.get("subType", "none"),
            event_type=EventType.NONE,
            is_throwing=is_throwing,
            incoming=list(raw.get("incoming", [])),
            outgoing=list(raw.get("outgoing", [])),
            position=BPMNElement._parse_position(raw),
            properties=BPMNElement._parse_properties(raw),
        )

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data["event_type"] = self.event_type.value
        data["is_throwing"] = self.is_throwing
        return data


# ===========================================================================
# TASK
# ===========================================================================

@dataclass
class Task(BPMNElement):
    """Task - Rule #3"""
    task_type: str = "task"

    def __init__(self, id: str, name: str = "", sub_type: str = "task",
                 task_type: str = "task", **kwargs):
        self.task_type = task_type or sub_type

        # Map ke BPMNElementType
        type_map = {
            "userTask": BPMNElementType.USER_TASK,
            "serviceTask": BPMNElementType.SERVICE_TASK,
            "manualTask": BPMNElementType.MANUAL_TASK,
            "scriptTask": BPMNElementType.SCRIPT_TASK,
            "businessRuleTask": BPMNElementType.BUSINESS_RULE_TASK,
            "sendTask": BPMNElementType.SEND_TASK,
            "receiveTask": BPMNElementType.RECEIVE_TASK,
        }
        element_type = type_map.get(self.task_type, BPMNElementType.TASK)

        super().__init__(
            id=id,
            name=name or f"Task_{id}",
            element_type=element_type,
            sub_type=sub_type,
            **kwargs
        )

    @classmethod
    def from_json(cls, raw: Dict) -> "Task":
        """Parse Task dari raw JSON dict"""
        sub_type = raw.get("subType", "task")
        return cls(
            id=raw["id"],
            name=raw.get("name", ""),
            sub_type=sub_type,
            task_type=sub_type,
            incoming=list(raw.get("incoming", [])),
            outgoing=list(raw.get("outgoing", [])),
            position=BPMNElement._parse_position(raw),
            properties=BPMNElement._parse_properties(raw),
        )

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data["task_type"] = self.task_type
        return data


# ===========================================================================
# SUBPROCESS
# ===========================================================================

@dataclass
class SubProcess(BPMNElement):
    """
    Sub-Process / Call Activity - Rule #5.
    subType bisa: "subProcess" atau "callActivity"
    """
    is_call_activity: bool = False
    called_element: Optional[str] = None
    hierarchy: Optional[Dict] = None

    def __init__(self, id: str, name: str = "", sub_type: str = "subProcess",
                 is_call_activity: bool = False,
                 called_element: Optional[str] = None,
                 hierarchy: Optional[Dict] = None,
                 **kwargs):
        self.is_call_activity = is_call_activity
        self.called_element = called_element
        self.hierarchy = hierarchy

        element_type = (
            BPMNElementType.CALL_ACTIVITY if is_call_activity
            else BPMNElementType.SUB_PROCESS
        )

        super().__init__(
            id=id,
            name=name or f"SubProcess_{id}",
            element_type=element_type,
            sub_type=sub_type,
            **kwargs
        )

    @classmethod
    def from_json(cls, raw: Dict) -> "SubProcess":
        """Parse SubProcess/CallActivity dari raw JSON dict"""
        sub_type = raw.get("subType", "subProcess")
        is_call = sub_type == "callActivity"
        return cls(
            id=raw["id"],
            name=raw.get("name", ""),
            sub_type=sub_type,
            is_call_activity=is_call,
            called_element=raw.get("calledElement"),
            hierarchy=raw.get("hierarchy"),
            incoming=list(raw.get("incoming", [])),
            outgoing=list(raw.get("outgoing", [])),
            position=BPMNElement._parse_position(raw),
            properties=BPMNElement._parse_properties(raw),
        )

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data["is_call_activity"] = self.is_call_activity
        data["called_element"] = self.called_element
        return data


# ===========================================================================
# GATEWAY BASE
# ===========================================================================

@dataclass
class Gateway(BPMNElement):
    """
    Base class untuk semua Gateway.
    direction ditentukan dari incoming/outgoing count setelah semua flows diparse.
    """
    direction: GatewayDirection = GatewayDirection.UNSPECIFIED
    default_flow: Optional[str] = None

    def determine_direction(self):
        """Tentukan arah gateway berdasarkan incoming/outgoing"""
        self.direction = GatewayDirection.determine_from_flows(
            self.get_incoming_count(),
            self.get_outgoing_count()
        )

    def is_diverging(self) -> bool:
        return self.direction == GatewayDirection.DIVERGING

    def is_converging(self) -> bool:
        return self.direction == GatewayDirection.CONVERGING

    def is_mixed(self) -> bool:
        return self.direction == GatewayDirection.MIXED

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data["direction"] = self.direction.value
        data["default_flow"] = self.default_flow
        return data


# ===========================================================================
# PARALLEL GATEWAY
# ===========================================================================

@dataclass
class ParallelGateway(Gateway):
    """Parallel Gateway (+) - Rule #6 (Fork) / Rule #7 (Join)"""

    def __init__(self, id: str, name: str = "", sub_type: str = "parallelGateway",
                 direction: GatewayDirection = GatewayDirection.UNSPECIFIED, **kwargs):
        super().__init__(
            id=id,
            name=name or f"ParallelGateway_{id}",
            element_type=BPMNElementType.PARALLEL_GATEWAY,
            sub_type=sub_type,
            direction=direction,
            **kwargs
        )

    @classmethod
    def from_json(cls, raw: Dict) -> "ParallelGateway":
        """Parse ParallelGateway dari raw JSON dict"""
        return cls(
            id=raw["id"],
            name=raw.get("name", ""),
            sub_type=raw.get("subType", "parallelGateway"),
            incoming=list(raw.get("incoming", [])),
            outgoing=list(raw.get("outgoing", [])),
            position=BPMNElement._parse_position(raw),
            properties=BPMNElement._parse_properties(raw),
        )


# ===========================================================================
# EXCLUSIVE GATEWAY
# ===========================================================================

@dataclass
class ExclusiveGateway(Gateway):
    """Exclusive Gateway (X) - Rule #8 (Decision) / Rule #9 (Merge)"""

    def __init__(self, id: str, name: str = "", sub_type: str = "exclusiveGateway",
                 direction: GatewayDirection = GatewayDirection.UNSPECIFIED, **kwargs):
        super().__init__(
            id=id,
            name=name or f"ExclusiveGateway_{id}",
            element_type=BPMNElementType.EXCLUSIVE_GATEWAY,
            sub_type=sub_type,
            direction=direction,
            **kwargs
        )

    @classmethod
    def from_json(cls, raw: Dict) -> "ExclusiveGateway":
        """Parse ExclusiveGateway dari raw JSON dict"""
        return cls(
            id=raw["id"],
            name=raw.get("name", ""),
            sub_type=raw.get("subType", "exclusiveGateway"),
            incoming=list(raw.get("incoming", [])),
            outgoing=list(raw.get("outgoing", [])),
            position=BPMNElement._parse_position(raw),
            properties=BPMNElement._parse_properties(raw),
        )


# ===========================================================================
# INCLUSIVE GATEWAY
# ===========================================================================

@dataclass
class InclusiveGateway(Gateway):
    """Inclusive Gateway (O) - OR-split/join"""

    def __init__(self, id: str, name: str = "", sub_type: str = "inclusiveGateway",
                 direction: GatewayDirection = GatewayDirection.UNSPECIFIED, **kwargs):
        super().__init__(
            id=id,
            name=name or f"InclusiveGateway_{id}",
            element_type=BPMNElementType.INCLUSIVE_GATEWAY,
            sub_type=sub_type,
            direction=direction,
            **kwargs
        )

    @classmethod
    def from_json(cls, raw: Dict) -> "InclusiveGateway":
        return cls(
            id=raw["id"],
            name=raw.get("name", ""),
            sub_type=raw.get("subType", "inclusiveGateway"),
            incoming=list(raw.get("incoming", [])),
            outgoing=list(raw.get("outgoing", [])),
            position=BPMNElement._parse_position(raw),
            properties=BPMNElement._parse_properties(raw),
        )


# ===========================================================================
# SEQUENCE FLOW
# ===========================================================================

@dataclass
class SequenceFlow:
    """
    Sequence Flow.

    Di JSON MongoDB, `incoming` = [source_element_id] dan `outgoing` = [target_element_id].
    Dari sini kita ambil source_ref = incoming[0], target_ref = outgoing[0].
    """
    id: str
    source_ref: str       # ID elemen sumber (bukan flow ID)
    target_ref: str       # ID elemen target (bukan flow ID)
    name: str = ""
    condition: Optional[str] = None
    is_default: bool = False

    def __post_init__(self):
        if not self.id:
            raise ValueError("SequenceFlow ID cannot be empty")
        if not self.source_ref:
            raise ValueError("SequenceFlow source_ref cannot be empty")
        if not self.target_ref:
            raise ValueError("SequenceFlow target_ref cannot be empty")

    @classmethod
    def from_json(cls, raw: Dict) -> "SequenceFlow":
        """
        Parse SequenceFlow dari raw JSON dict.
        incoming[0] = source element ID
        outgoing[0] = target element ID
        """
        incoming = raw.get("incoming", [])
        outgoing = raw.get("outgoing", [])

        source_ref = incoming[0] if incoming else ""
        target_ref = outgoing[0] if outgoing else ""

        props = raw.get("properties") or {}
        label = props.get("label", "")

        return cls(
            id=raw["id"],
            source_ref=source_ref,
            target_ref=target_ref,
            name=raw.get("name", "") or label or "",
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "source_ref": self.source_ref,
            "target_ref": self.target_ref,
            "name": self.name,
            "condition": self.condition,
            "is_default": self.is_default,
        }

    def __repr__(self):
        return f"SequenceFlow(id={self.id}, {self.source_ref}→{self.target_ref})"