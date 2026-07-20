"""
BPMNDiagram
Container untuk semua elemen BPMN yang di-parse dari JSON MongoDB.

Dapat di-parse langsung dari `parsed_data` yang diambil dari MongoDB
(hasil dari BPMN-MultiFormat-Parser).

Skema JSON:
  parsed_data:
    flowObjects:
      startEvent:       [{...}]
      endEvent:         [{...}]
      intermediateEvent:[{...}]
      gateway:          [{..., subType: "exclusiveGateway"|"parallelGateway"|...}]
      task:             [{...}]
      subprocess:       [{...}]
    connector:
      sequenceFlows:    [{...}]
"""
from typing import Dict, List, Optional, Any
import logging

from .elements import (
    BPMNElement, StartEvent, EndEvent, Task, SubProcess,
    Gateway, ParallelGateway, ExclusiveGateway, InclusiveGateway,
    SequenceFlow, IntermediateEvent
)
from .enums import BPMNElementType, GatewayDirection

logger = logging.getLogger(__name__)


class BPMNDiagram:
    """
    Container untuk BPMN Diagram yang di-parse dari JSON MongoDB.

    Attributes:
        id          : document _id dari MongoDB (opsional)
        process_id  : ID proses utama (dari pool_processRef)
        name        : nama BPMN file
        elements    : {element_id: BPMNElement}
        sequence_flows: {flow_id: SequenceFlow}
        start_events: [element_id]
        end_events  : [element_id]
    """

    def __init__(self, name: str = "BPMN Diagram",
                 diagram_id: Optional[str] = None,
                 process_id: Optional[str] = None):
        self.id = diagram_id
        self.process_id = process_id
        self.name = name
        self.elements: Dict[str, BPMNElement] = {}
        self.sequence_flows: Dict[str, SequenceFlow] = {}
        self.start_events: List[str] = []
        self.end_events: List[str] = []

    # =========================================================================
    # FACTORY - Parse dari JSON MongoDB
    # =========================================================================

    @classmethod
    def from_json(cls, parsed_data: Dict) -> "BPMNDiagram":
        """
        Parse BPMNDiagram dari `parsed_data` hasil MongoDB BPMN-MultiFormat-Parser.

        Args:
            parsed_data: dict hasil `doc['parsed_data']` dari MongoDB

        Returns:
            BPMNDiagram yang sudah terisi elemen dan flows
        """
        # --- Metadata ---
        meta = parsed_data.get("metadata") or {}
        name = meta.get("name", "BPMN Diagram")
        diagram_id = meta.get("id")

        diagram = cls(name=name, diagram_id=diagram_id)

        # --- Parse flow objects ---
        flow_objects = parsed_data.get("flowObjects") or {}

        diagram._parse_start_events(flow_objects.get("startEvent") or [])
        diagram._parse_end_events(flow_objects.get("endEvent") or [])
        diagram._parse_intermediate_events(flow_objects.get("intermediateEvent") or [])
        diagram._parse_tasks(flow_objects.get("task") or [])
        diagram._parse_subprocesses(flow_objects.get("subprocess") or [])
        diagram._parse_gateways(flow_objects.get("gateway") or [])

        # --- Parse sequence flows ---
        connector = parsed_data.get("connector") or {}
        diagram._parse_sequence_flows(connector.get("sequenceFlows") or [])

        # --- Auto-determine process_id dari first element properties ---
        if not diagram.process_id:
            for elem in diagram.elements.values():
                pool_ref = elem.properties.get("pool_processRef")
                if pool_ref:
                    diagram.process_id = pool_ref
                    break

        # --- Auto-determine gateway directions ---
        diagram._resolve_gateway_directions()

        logger.info(
            f"[BPMNDiagram.from_json] Parsed '{name}': "
            f"{len(diagram.elements)} elements, "
            f"{len(diagram.sequence_flows)} flows"
        )

        return diagram

    # =========================================================================
    # INTERNAL PARSERS
    # =========================================================================

    def _add_element(self, element: BPMNElement):
        """Tambahkan elemen, tracking start/end events."""
        if element.id in self.elements:
            logger.warning(f"Duplicate element ID: {element.id}, skipping.")
            return
        self.elements[element.id] = element
        if isinstance(element, StartEvent):
            self.start_events.append(element.id)
        elif isinstance(element, EndEvent):
            self.end_events.append(element.id)

    def _parse_start_events(self, raw_list: List[Dict]):
        for raw in raw_list:
            self._add_element(StartEvent.from_json(raw))

    def _parse_end_events(self, raw_list: List[Dict]):
        for raw in raw_list:
            self._add_element(EndEvent.from_json(raw))

    def _parse_intermediate_events(self, raw_list: List[Dict]):
        for raw in raw_list:
            self._add_element(IntermediateEvent.from_json(raw))

    def _parse_tasks(self, raw_list: List[Dict]):
        for raw in raw_list:
            self._add_element(Task.from_json(raw))

    def _parse_subprocesses(self, raw_list: List[Dict]):
        for raw in raw_list:
            self._add_element(SubProcess.from_json(raw))

    def _parse_gateways(self, raw_list: List[Dict]):
        """
        Parse gateway berdasarkan subType:
          - "parallelGateway"  -> ParallelGateway
          - "exclusiveGateway" -> ExclusiveGateway
          - "inclusiveGateway" -> InclusiveGateway
          - lainnya            -> ExclusiveGateway (fallback)
        """
        for raw in raw_list:
            sub_type_val = raw.get("subType", "")
            sub_type = sub_type_val.lower() if isinstance(sub_type_val, str) else ""
            if "parallel" in sub_type:
                self._add_element(ParallelGateway.from_json(raw))
            elif "inclusive" in sub_type:
                self._add_element(InclusiveGateway.from_json(raw))
            else:
                # default = exclusive
                self._add_element(ExclusiveGateway.from_json(raw))

    def _parse_sequence_flows(self, raw_list: List[Dict]):
        for raw in raw_list:
            try:
                flow = SequenceFlow.from_json(raw)
                if flow.id in self.sequence_flows:
                    logger.warning(f"Duplicate flow ID: {flow.id}, skipping.")
                    continue
                self.sequence_flows[flow.id] = flow
            except (KeyError, IndexError, ValueError) as e:
                logger.warning(f"Skipping invalid flow {raw.get('id', '?')}: {e}")

    def _resolve_gateway_directions(self):
        """
        Determine gateway direction (DIVERGING/CONVERGING) berdasarkan
        jumlah incoming/outgoing flow yang sudah di-parse.
        """
        for elem in self.elements.values():
            if isinstance(elem, Gateway):
                elem.determine_direction()
                logger.debug(
                    f"Gateway {elem.id}: {elem.get_incoming_count()} in, "
                    f"{elem.get_outgoing_count()} out -> {elem.direction.value}"
                )

    # =========================================================================
    # QUERY METHODS
    # =========================================================================

    def get_element(self, element_id: str) -> Optional[BPMNElement]:
        return self.elements.get(element_id)

    def get_flow(self, flow_id: str) -> Optional[SequenceFlow]:
        return self.sequence_flows.get(flow_id)

    def get_incoming_flows(self, element_id: str) -> List[SequenceFlow]:
        """Get semua SequenceFlow yang masuk ke element ini."""
        element = self.get_element(element_id)
        if not element:
            return []
        return [
            self.sequence_flows[fid]
            for fid in element.incoming
            if fid in self.sequence_flows
        ]

    def get_outgoing_flows(self, element_id: str) -> List[SequenceFlow]:
        """Get semua SequenceFlow yang keluar dari element ini."""
        element = self.get_element(element_id)
        if not element:
            return []
        return [
            self.sequence_flows[fid]
            for fid in element.outgoing
            if fid in self.sequence_flows
        ]

    def get_source_element(self, flow_id: str) -> Optional[BPMNElement]:
        flow = self.get_flow(flow_id)
        if not flow:
            return None
        return self.get_element(flow.source_ref)

    def get_target_element(self, flow_id: str) -> Optional[BPMNElement]:
        flow = self.get_flow(flow_id)
        if not flow:
            return None
        return self.get_element(flow.target_ref)

    def get_elements_by_type(self, element_type: BPMNElementType) -> List[BPMNElement]:
        return [e for e in self.elements.values() if e.element_type == element_type]

    def get_all_tasks(self) -> List[Task]:
        return [e for e in self.elements.values() if BPMNElementType.is_task(e.element_type)]

    def get_all_gateways(self) -> List[Gateway]:
        return [e for e in self.elements.values() if BPMNElementType.is_gateway(e.element_type)]

    def get_all_subprocesses(self) -> List[SubProcess]:
        return [e for e in self.elements.values() if BPMNElementType.is_subprocess(e.element_type)]

    # =========================================================================
    # MANUAL ADD (backward compat)
    # =========================================================================

    def add_element(self, element: BPMNElement):
        """Tambah elemen secara manual."""
        self._add_element(element)

    def add_sequence_flow(self, flow: SequenceFlow):
        """Tambah sequence flow secara manual."""
        if flow.id in self.sequence_flows:
            raise ValueError(f"SequenceFlow with ID {flow.id} already exists")
        self.sequence_flows[flow.id] = flow

    # =========================================================================
    # VALIDATION
    # =========================================================================

    def validate(self) -> List[str]:
        """Validate diagram - return list of error strings."""
        errors = []

        if not self.start_events:
            errors.append("Diagram must have at least one start event")
        if not self.end_events:
            errors.append("Diagram must have at least one end event")

        for elem in self.elements.values():
            for fid in elem.incoming:
                if fid not in self.sequence_flows:
                    errors.append(
                        f"Element {elem.id} references non-existent incoming flow {fid}"
                    )
            for fid in elem.outgoing:
                if fid not in self.sequence_flows:
                    errors.append(
                        f"Element {elem.id} references non-existent outgoing flow {fid}"
                    )

        for flow in self.sequence_flows.values():
            if flow.source_ref and flow.source_ref not in self.elements:
                errors.append(
                    f"Flow {flow.id} references non-existent source {flow.source_ref}"
                )
            if flow.target_ref and flow.target_ref not in self.elements:
                errors.append(
                    f"Flow {flow.id} references non-existent target {flow.target_ref}"
                )

        return errors

    # =========================================================================
    # SERIALIZATION
    # =========================================================================

    def to_dict(self) -> Dict:
        return {
            "_id": self.id,
            "process_id": self.process_id,
            "name": self.name,
            "elements": [e.to_dict() for e in self.elements.values()],
            "sequence_flows": [f.to_dict() for f in self.sequence_flows.values()],
            "start_events": self.start_events,
            "end_events": self.end_events,
            "statistics": {
                "element_count": len(self.elements),
                "flow_count": len(self.sequence_flows),
                "start_event_count": len(self.start_events),
                "end_event_count": len(self.end_events),
                "task_count": len(self.get_all_tasks()),
                "gateway_count": len(self.get_all_gateways()),
                "subprocess_count": len(self.get_all_subprocesses()),
            }
        }

    def __repr__(self):
        return (
            f"BPMNDiagram(name={self.name}, "
            f"elements={len(self.elements)}, "
            f"flows={len(self.sequence_flows)})"
        )