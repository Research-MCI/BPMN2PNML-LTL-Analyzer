"""
endEvent.py  (new_xpdl)
=======================
Parser untuk EndEvent XPDL (Bizagi).

Struktur XPDL:
  <Activity>
    <Event>
      <EndEvent Result="None|Message|Error|Signal|Compensation|Cancel|Terminate|Multiple">
        [<TriggerResultMessage /> | <TriggerResultSignal /> | ...]
      </EndEvent>
    </Event>
  </Activity>

Pemetaan Result → subType (konsisten dengan BPMN):
  None         → "none"
  Message      → "messageEventDefinition"
  Error        → "errorEventDefinition"
  Signal       → "signalEventDefinition"
  Compensation → "compensateEventDefinition"
  Cancel       → "cancelEventDefinition"
  Terminate    → "terminateEventDefinition"
  Escalation   → "escalationEventDefinition"
  Multiple     → "multipleEventDefinition"
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Set

_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


_RESULT_MAP = {
    "none":         "none",
    "message":      "messageEventDefinition",
    "error":        "errorEventDefinition",
    "signal":       "signalEventDefinition",
    "compensation": "compensateEventDefinition",
    "cancel":       "cancelEventDefinition",
    "terminate":    "terminateEventDefinition",
    "escalation":   "escalationEventDefinition",
    "link":         "linkEventDefinition",
    "multiple":     "multipleEventDefinition",
}


def _resolve_end_subtype(end_elem: ET.Element) -> str:
    result = end_elem.attrib.get("Result", "None").lower()
    return _RESULT_MAP.get(result, "none")


def _build_transition_index(process_elem: ET.Element) -> Dict[str, Dict[str, List[str]]]:
    """Sama dengan startEvent._build_transition_index — bangun incoming/outgoing dari Transitions."""
    idx: Dict[str, Dict[str, List[str]]] = {}

    def _ensure(aid: str):
        if aid not in idx:
            idx[aid] = {"incoming": [], "outgoing": []}

    trans_elem = process_elem.find(_xpdl("Transitions"))
    if trans_elem is None:
        trans_elem = process_elem.find("Transitions")
    if trans_elem is None:
        return idx

    for tr in trans_elem:
        if _local(tr.tag) != "Transition":
            continue
        tr_id = tr.attrib.get("Id", "") or tr.attrib.get("id", "")
        fr    = tr.attrib.get("From", "")
        to    = tr.attrib.get("To", "")
        if fr:
            _ensure(fr)
            if tr_id not in idx[fr]["outgoing"]:
                idx[fr]["outgoing"].append(tr_id)
        if to:
            _ensure(to)
            if tr_id not in idx[to]["incoming"]:
                idx[to]["incoming"].append(tr_id)

    return idx


def parse_end_events(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None
) -> List[dict]:
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

    results: List[dict] = []
    seen_ids: Set[str] = set()

    wf_processes = root.find(_xpdl("WorkflowProcesses"))
    if wf_processes is None:
        wf_processes = root.find("WorkflowProcesses")
    if wf_processes is None:
        return results

    for wp in wf_processes:
        if _local(wp.tag) != "WorkflowProcess":
            continue

        process_id = wp.attrib.get("Id", "") or wp.attrib.get("id", "")
        if called_process_ids and process_id in called_process_ids:
            continue

        tr_idx = _build_transition_index(wp)

        activities_elem = wp.find(_xpdl("Activities"))
        if activities_elem is None:
            activities_elem = wp.find("Activities")
        if activities_elem is None:
            continue

        for act in activities_elem:
            if _local(act.tag) != "Activity":
                continue

            event_elem = act.find(_xpdl("Event"))
            if event_elem is None:
                event_elem = act.find("Event")
            if event_elem is None:
                continue

            end_elem = event_elem.find(_xpdl("EndEvent"))
            if end_elem is None:
                end_elem = event_elem.find("EndEvent")
            if end_elem is None:
                continue

            act_id   = act.attrib.get("Id", "") or act.attrib.get("id", "")
            act_name = act.attrib.get("Name", "") or None

            if not act_id or act_id in seen_ids:
                continue
            seen_ids.add(act_id)

            sub_type = _resolve_end_subtype(end_elem)

            tr_info  = tr_idx.get(act_id, {})
            incoming = tr_info.get("incoming", [])
            outgoing = []  # endEvent selalu []

            doc_elem = act.find(_xpdl("Documentation"))
            if doc_elem is None:
                doc_elem = act.find("Documentation")
            documentation = doc_elem.text.strip() if (doc_elem is not None and doc_elem.text) else None

            ext = build_extension_elements(act, definitions)

            bounds = None
            if shape_index:
                entry = shape_index.get(act_id)
                if entry:
                    bounds = entry.get("bounds")

            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(act_id, shape_index, lanes)

            results.append({
                "id":      act_id,
                "name":    act_name,
                "type":    "endEvent",
                "subType": sub_type,
                "incoming": incoming,
                "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           act_name,
                }
            })

    return results


def parse_end_events_all(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None
) -> dict:
    return {
        "endEvent": parse_end_events(
            root, definitions, lanes, shape_index, called_process_ids
        )
    }
