"""
BPMN Enums
Definisi enum untuk tipe elemen BPMN dan gateway direction
"""
from enum import Enum


class BPMNElementType(Enum):
    """Tipe elemen BPMN"""
    # Events
    START_EVENT = "startEvent"
    END_EVENT = "endEvent"
    INTERMEDIATE_CATCH_EVENT = "intermediateCatchEvent"
    INTERMEDIATE_THROW_EVENT = "intermediateThrowEvent"
    BOUNDARY_EVENT = "boundaryEvent"
    
    # Tasks
    TASK = "task"
    USER_TASK = "userTask"
    SERVICE_TASK = "serviceTask"
    MANUAL_TASK = "manualTask"
    SCRIPT_TASK = "scriptTask"
    BUSINESS_RULE_TASK = "businessRuleTask"
    SEND_TASK = "sendTask"
    RECEIVE_TASK = "receiveTask"
    
    # Sub-Process
    SUB_PROCESS = "subProcess"
    CALL_ACTIVITY = "callActivity"
    
    # Gateways
    EXCLUSIVE_GATEWAY = "exclusiveGateway"
    PARALLEL_GATEWAY = "parallelGateway"
    INCLUSIVE_GATEWAY = "inclusiveGateway"
    EVENT_BASED_GATEWAY = "eventBasedGateway"
    COMPLEX_GATEWAY = "complexGateway"
    
    # Flows
    SEQUENCE_FLOW = "sequenceFlow"
    
    @classmethod
    def is_task(cls, element_type: 'BPMNElementType') -> bool:
        """Check if element type is a task"""
        task_types = {
            cls.TASK, cls.USER_TASK, cls.SERVICE_TASK,
            cls.MANUAL_TASK, cls.SCRIPT_TASK, cls.BUSINESS_RULE_TASK,
            cls.SEND_TASK, cls.RECEIVE_TASK
        }
        return element_type in task_types
    
    @classmethod
    def is_subprocess(cls, element_type: 'BPMNElementType') -> bool:
        """Check if element type is a sub-process"""
        return element_type in {cls.SUB_PROCESS, cls.CALL_ACTIVITY}
    
    @classmethod
    def is_intermediate_event(cls, element_type: 'BPMNElementType') -> bool:
        """Check if element type is an intermediate event"""
        return element_type in {
            cls.INTERMEDIATE_CATCH_EVENT,
            cls.INTERMEDIATE_THROW_EVENT,
            cls.BOUNDARY_EVENT
        }
    
    @classmethod
    def is_gateway(cls, element_type: 'BPMNElementType') -> bool:
        """Check if element type is a gateway"""
        return element_type in {
            cls.EXCLUSIVE_GATEWAY,
            cls.PARALLEL_GATEWAY,
            cls.INCLUSIVE_GATEWAY,
            cls.EVENT_BASED_GATEWAY,
            cls.COMPLEX_GATEWAY
        }


class GatewayDirection(Enum):
    """Arah gateway (diverging/converging)"""
    DIVERGING = "Diverging"      # Split/Fork/Decision (1 input, N outputs)
    CONVERGING = "Converging"    # Join/Merge (N inputs, 1 output)
    MIXED = "Mixed"              # Both (N inputs, N outputs)
    UNSPECIFIED = "Unspecified"  # Not specified in BPMN
    
    @classmethod
    def from_string(cls, value: str) -> 'GatewayDirection':
        """Convert string to GatewayDirection"""
        if not value:
            return cls.UNSPECIFIED
        
        value_lower = value.lower()
        if value_lower in ["diverging", "diverge", "split", "fork"]:
            return cls.DIVERGING
        elif value_lower in ["converging", "converge", "merge", "join"]:
            return cls.CONVERGING
        elif value_lower in ["mixed"]:
            return cls.MIXED
        else:
            return cls.UNSPECIFIED
    
    @classmethod
    def determine_from_flows(cls, incoming_count: int, outgoing_count: int) -> 'GatewayDirection':
        """
        Determine gateway direction from flow counts.

        Catatan riset (TA): batasan "minimal 2 cabang" sengaja DILONGGARKAN.
        Sebelumnya gateway 1-in/1-out (mis. split malformed dengan 1 cabang keluar /
        "Gateway Violation") menghasilkan UNSPECIFIED, sehingga tidak ada transformer
        yang cocok DAN gateway tidak masuk transformation order -> Petri Net TERPUTUS,
        dan modul analisis PNML setelahnya tidak bisa memberi verdict.

        Sekarang gateway cukup punya >=1 incoming dan >=1 outgoing untuk diklasifikasi
        (diverging/converging), sehingga selalu dikonversi menjadi struktur yang
        terhubung. Kasus 1-in/1-out dipetakan ke DIVERGING; secara struktur identik
        dengan CONVERGING untuk satu jalur (P_in -> t -> P_out), jadi konektivitas
        terjaga apa pun pilihannya. UNSPECIFIED hanya untuk gateway menggantung
        (tidak punya incoming atau tidak punya outgoing) yang memang tak bisa dihubungkan.
        """
        if incoming_count == 0 or outgoing_count == 0:
            return cls.UNSPECIFIED
        if incoming_count > 1 and outgoing_count > 1:
            return cls.MIXED
        if incoming_count > 1:          # >1 in, tepat 1 out -> join/merge
            return cls.CONVERGING
        # sisanya: tepat 1 in, >=1 out -> fork/split (termasuk degenerate 1 cabang)
        return cls.DIVERGING


class EventType(Enum):
    """Tipe event dalam BPMN"""
    NONE = "none"
    MESSAGE = "message"
    TIMER = "timer"
    ERROR = "error"
    ESCALATION = "escalation"
    CANCEL = "cancel"
    COMPENSATION = "compensation"
    CONDITIONAL = "conditional"
    LINK = "link"
    SIGNAL = "signal"
    TERMINATE = "terminate"
    MULTIPLE = "multiple"
    PARALLEL_MULTIPLE = "parallelMultiple"