"""
BPMN-JSON Parser.

Turns the Multi-Format Parser JSON output (see ``dataset/**/*.json``) into a
``BpmnGraph``.

JSON shape (relevant parts)::

    {
      "filename": "Tab_1.bpmn",
      "model_id": "6a0d50343dc5ebf0632b1a04",
      "result": {
        "metadata": { "id": "Definitions_0", "name": "Tab_1.bpmn", ... },
        "flowObjects": { "task": [...], "gateway": [...], "startEvent": [...], ... },
        "connector":   { "sequenceFlows": [...], "messageFlows": [...], ... },
        "swimlanes":   { "pools": [...], "lanes": [...] }
      }
    }

Adjacency convention in the source JSON:
- A flow object's ``incoming`` / ``outgoing`` arrays hold **flow ids**.
- A ``sequenceFlow``'s ``incoming`` array holds its **source element id(s)** and
  ``outgoing`` holds its **target element id(s)**.
"""

import json
from typing import Any, Dict, List

from bpmn_ltl.core.models.bpmn import BpmnGraph, BpmnElement, Flow, Pool, ElementType, FlowType
from .exceptions import BpmnParseError, BpmnStructureError


def extract_model_id(bpmn_json: Dict[str, Any]) -> str:
    """
    Resolve the identifier used to correlate a BPMN model with its PNML pair.

    Fallback order (most → least authoritative):
      1. top-level ``model_id``
      2. ``result.metadata.id``
      3. ``filename`` (without extension)

    Raises:
        BpmnStructureError: if none of the identifiers can be found.
    """
    if not isinstance(bpmn_json, dict):
        raise BpmnStructureError("BPMN JSON root must be an object")

    model_id = bpmn_json.get("model_id")
    if model_id:
        return str(model_id)

    result = bpmn_json.get("result") or {}
    meta_id = (result.get("metadata") or {}).get("id")
    if meta_id:
        return str(meta_id)

    filename = bpmn_json.get("filename") or (result.get("metadata") or {}).get("name")
    if filename:
        return str(filename).rsplit(".", 1)[0]

    raise BpmnStructureError(
        "Cannot determine model_id (no model_id / metadata.id / filename present)"
    )


def _first(seq: List[str]) -> Any:
    return seq[0] if seq else None


class BpmnJsonParser:
    """Parse a BPMN-JSON dict into a :class:`BpmnGraph`."""

    # JSON ``type`` string -> ElementType
    _TYPE_MAP = {
        "startEvent": ElementType.START_EVENT,
        "endEvent": ElementType.END_EVENT,
        "intermediateEvent": ElementType.INTERMEDIATE_EVENT,
        "task": ElementType.TASK,
        "subprocess": ElementType.SUBPROCESS,
        "gateway": ElementType.GATEWAY,
    }

    def parse_string(self, json_text: str) -> BpmnGraph:
        try:
            data = json.loads(json_text)
        except (ValueError, TypeError) as e:
            raise BpmnParseError(f"Invalid JSON: {e}")
        return self.parse(data)

    def parse(self, bpmn_json: Dict[str, Any]) -> BpmnGraph:
        if not isinstance(bpmn_json, dict):
            raise BpmnStructureError("BPMN JSON root must be an object")

        result = bpmn_json.get("result")
        if not isinstance(result, dict):
            raise BpmnStructureError("Missing 'result' object in BPMN JSON")

        model_id = extract_model_id(bpmn_json)
        metadata = result.get("metadata") or {}
        name = metadata.get("name") or bpmn_json.get("filename")

        graph = BpmnGraph(
            model_id=model_id,
            name=name,
            metadata={
                "internal_model_id": bpmn_json.get("model_id"),
                "filename": bpmn_json.get("filename"),
                "parser_version": metadata.get("parserVersion"),
                "source_format": metadata.get("sourceFormat"),
            },
        )

        self._parse_flow_objects(result.get("flowObjects") or {}, graph)
        self._parse_connectors(result.get("connector") or {}, graph)
        self._parse_pools(result.get("swimlanes") or {}, graph)

        return graph

    # ----- helpers ---------------------------------------------------------

    def _props(self, item: Dict[str, Any]) -> Dict[str, Any]:
        return item.get("properties") or {}

    def _parse_flow_objects(self, flow_objects: Dict[str, Any], graph: BpmnGraph) -> None:
        for bucket, items in flow_objects.items():
            if not isinstance(items, list):
                continue
            for item in items:
                try:
                    eid = item["id"]
                except (KeyError, TypeError):
                    raise BpmnStructureError("Flow object without 'id'", {"bucket": bucket})
                type_str = item.get("type") or bucket
                etype = self._TYPE_MAP.get(type_str)
                if etype is None:
                    # Unknown bucket → skip but keep going (robust to schema growth)
                    continue
                props = self._props(item)
                graph.elements[eid] = BpmnElement(
                    id=eid,
                    type=etype,
                    sub_type=item.get("subType"),
                    name=item.get("name"),
                    incoming=list(item.get("incoming") or []),
                    outgoing=list(item.get("outgoing") or []),
                    pool_process_ref=props.get("pool_processRef"),
                    lane_id=props.get("lane_id"),
                )

    def _parse_connectors(self, connector: Dict[str, Any], graph: BpmnGraph) -> None:
        bucket_to_type = {
            "sequenceFlows": FlowType.SEQUENCE,
            "messageFlows": FlowType.MESSAGE,
            "association": FlowType.ASSOCIATION,
        }
        for bucket, ftype in bucket_to_type.items():
            for item in connector.get(bucket) or []:
                fid = item.get("id")
                if not fid:
                    continue
                props = self._props(item)
                graph.flows[fid] = Flow(
                    id=fid,
                    flow_type=ftype,
                    source=_first(item.get("incoming") or []),
                    target=_first(item.get("outgoing") or []),
                    name=item.get("name"),
                    pool_process_ref=props.get("pool_processRef"),
                )

    def _parse_pools(self, swimlanes: Dict[str, Any], graph: BpmnGraph) -> None:
        for item in swimlanes.get("pools") or []:
            pid = item.get("id")
            if not pid:
                continue
            graph.pools[pid] = Pool(
                id=pid,
                process_ref=item.get("processRef"),
                name=item.get("name"),
            )
