"""
intermediateEvent.py  (new_xpdl)
=================================
Parser untuk IntermediateEvent XPDL (Bizagi).

Struktur XPDL:
  <Activity>
    <Event>
      <IntermediateEvent Trigger="..." [IsAttached="true" Target="..."]>
        ...
      </IntermediateEvent>
    </Event>
  </Activity>

Pemetaan Trigger → subType:
  None         → "none"
  Message      → "messageEventDefinition"
  Timer        → "timerEventDefinition"
  Error        → "errorEventDefinition"
  Signal       → "signalEventDefinition"
  Compensation → "compensateEventDefinition"
  Conditional  → "conditionalEventDefinition"
  Escalation   → "escalationEventDefinition"
  Cancel       → "cancelEventDefinition"
  Link         → "linkEventDefinition"
  Multiple     → "multipleEventDefinition"

Boundary Event:
  Jika <IntermediateEvent IsAttached="true" Target="..."> maka ini adalah
  boundary event yang melekat pada subprocess. Ia TIDAK masuk ke intermediateEvent list,
  melainkan ditangani oleh subprocess.py sebagai boundaryEvent.

Type Output:
  Bizagi XPDL tidak membedakan Throw vs Catch di atribut tag (berbeda dari BPMN).
  Untuk kompatibilitas, semua IntermediateEvent non-boundary di-output sebagai:
    type = "intermediateEvent"   (generic, karena XPDL tidak bedakan Throw/Catch)
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Set

_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


_TRIGGER_MAP = {
    "none":         "none",
    "message":      "messageEventDefinition",
    "timer":        "timerEventDefinition",
    "error":        "errorEventDefinition",
    "signal":       "signalEventDefinition",
    "compensation": "compensateEventDefinition",
    "conditional":  "conditionalEventDefinition",
    "escalation":   "escalationEventDefinition",
    "cancel":       "cancelEventDefinition",
    "link":         "linkEventDefinition",
    "multiple":     "multipleEventDefinition",
}

# Trigger yang secara semantik selalu catch (tidak ada versi throw)
_CATCH_ONLY_TRIGGERS = {"timer", "error", "conditional", "cancel"}


def _resolve_intermediate_type_and_subtype(ie_elem: ET.Element):
    """
    Kembalikan (type, subType) untuk intermediate event.

    type bisa:
      - "intermediateThrowEvent"  jika ada child dengan CatchThrow="THROW"
      - "intermediateCatchEvent"  jika ada child dengan CatchThrow="CATCH",
                                  atau trigger bersifat inherently catch-only
      - "intermediateEvent"       jika tidak dapat ditentukan (fallback)
    """
    trigger = ie_elem.attrib.get("Trigger", "None").lower()
    sub_type = _TRIGGER_MAP.get(trigger, "none")

    # Cek atribut CatchThrow pada child element IntermediateEvent
    catch_throw = None
    for child in ie_elem:
        ct = child.attrib.get("CatchThrow", "").upper()
        if ct in ("CATCH", "THROW"):
            catch_throw = ct
            break

    if catch_throw == "THROW":
        ev_type = "intermediateThrowEvent"
    elif catch_throw == "CATCH":
        ev_type = "intermediateCatchEvent"
    elif trigger in _CATCH_ONLY_TRIGGERS:
        ev_type = "intermediateCatchEvent"
    else:
        ev_type = "intermediateEvent"

    return ev_type, sub_type


def _build_transition_index(process_elem: ET.Element) -> Dict[str, Dict[str, List[str]]]:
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


def parse_intermediate_events(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None
) -> List[dict]:
    """
    Parse semua IntermediateEvent NON-boundary dari <WorkflowProcess><Activities>.

    Activity dengan <IntermediateEvent IsAttached="true"> DILEWATI di sini —
    mereka adalah boundary event dan ditangani di subprocess.py.
    """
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

            ie_elem = event_elem.find(_xpdl("IntermediateEvent"))
            if ie_elem is None:
                ie_elem = event_elem.find("IntermediateEvent")
            if ie_elem is None:
                continue

            # Skip boundary events
            is_attached = ie_elem.attrib.get("IsAttached", "false").lower()
            if is_attached == "true":
                continue

            act_id   = act.attrib.get("Id", "") or act.attrib.get("id", "")
            act_name = act.attrib.get("Name", "") or None

            if not act_id or act_id in seen_ids:
                continue
            seen_ids.add(act_id)

            ev_type, sub_type = _resolve_intermediate_type_and_subtype(ie_elem)

            tr_info  = tr_idx.get(act_id, {})
            incoming = tr_info.get("incoming", [])
            outgoing = tr_info.get("outgoing", [])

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
                "type":    ev_type,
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


def parse_intermediate_events_all(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None
) -> dict:
    return {
        "intermediateEvent": parse_intermediate_events(
            root, definitions, lanes, shape_index, called_process_ids
        )
    }
