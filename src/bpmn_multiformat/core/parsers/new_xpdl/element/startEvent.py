"""
startEvent.py  (new_xpdl)
=========================
Parser untuk StartEvent XPDL (Bizagi).

Struktur XPDL:
  <Activity Id="..." Name="...">
    <Event>
      <StartEvent Trigger="None|Message|Timer|Signal|Condition|Multiple|Compensation|Escalation|Error|Cancel|Link|Terminate">
        [<TriggerResultMessage /> | <TriggerTimer /> | ...]
      </StartEvent>
    </Event>
    <NodeGraphicsInfos>...</NodeGraphicsInfos>
  </Activity>

Pemetaan Trigger → subType (konsisten dengan BPMN):
  None          → "none"
  Message       → "messageEventDefinition"
  Timer         → "timerEventDefinition"
  Signal        → "signalEventDefinition"
  Condition     → "conditionalEventDefinition"
  Compensation  → "compensateEventDefinition"
  Escalation    → "escalationEventDefinition"
  Error         → "errorEventDefinition"
  Cancel        → "cancelEventDefinition"
  Link          → "linkEventDefinition"
  Terminate     → "terminateEventDefinition"
  Multiple      → "multipleEventDefinition"

Incoming / Outgoing:
  Dari <Transitions From/To> di WorkflowProcess yang sama.
  Kita bangun index transisi sekali di luar.
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Set

_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


# Pemetaan Trigger XPDL → subType BPMN-style
_TRIGGER_MAP = {
    "none":         "none",
    "message":      "messageEventDefinition",
    "timer":        "timerEventDefinition",
    "signal":       "signalEventDefinition",
    "conditional":  "conditionalEventDefinition",
    "compensation": "compensateEventDefinition",
    "escalation":   "escalationEventDefinition",
    "error":        "errorEventDefinition",
    "cancel":       "cancelEventDefinition",
    "link":         "linkEventDefinition",
    "terminate":    "terminateEventDefinition",
    "multiple":     "multipleEventDefinition",
}


def _resolve_start_subtype(start_elem: ET.Element) -> str:
    """Tentukan subType dari <StartEvent Trigger="...">."""
    trigger = start_elem.attrib.get("Trigger", "None").lower()
    return _TRIGGER_MAP.get(trigger, "none")


# ─────────────────────────────────────────────────────────────
# HELPER: bangun transition index untuk satu WorkflowProcess
# ─────────────────────────────────────────────────────────────

def _build_transition_index(process_elem: ET.Element) -> Dict[str, Dict[str, List[str]]]:
    """
    Bangun index {activity_id: {"incoming": [...], "outgoing": [...]}}
    dari <Transitions><Transition From To> dalam satu WorkflowProcess.
    """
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
        tr_id  = tr.attrib.get("Id", "") or tr.attrib.get("id", "")
        fr     = tr.attrib.get("From", "")
        to     = tr.attrib.get("To", "")

        if fr:
            _ensure(fr)
            if tr_id not in idx[fr]["outgoing"]:
                idx[fr]["outgoing"].append(tr_id)
        if to:
            _ensure(to)
            if tr_id not in idx[to]["incoming"]:
                idx[to]["incoming"].append(tr_id)

    return idx


# ─────────────────────────────────────────────────────────────
# PARSE START EVENTS
# ─────────────────────────────────────────────────────────────

def parse_start_events(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None
) -> List[dict]:
    """
    Parse semua StartEvent dari <WorkflowProcess><Activities><Activity>.

    Deteksi: Activity yang punya <Event><StartEvent>.
    Hanya mengambil dari level Activities langsung (top-level),
    bukan dari ActivitySet (itu ditangani oleh subprocess hierarchy).

    Parameters
    ----------
    root                : root element <Package>
    definitions         : tidak dipakai di XPDL (compat)
    lanes               : list lane dict dari parse_lanes
    shape_index         : hasil build_shape_index
    called_process_ids  : set WorkflowProcess.Id yang merupakan target SubFlow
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

        # Bangun transition index untuk proses ini
        tr_idx = _build_transition_index(wp)

        activities_elem = wp.find(_xpdl("Activities"))
        if activities_elem is None:
            activities_elem = wp.find("Activities")
        if activities_elem is None:
            continue

        for act in activities_elem:
            if _local(act.tag) != "Activity":
                continue

            # Cek apakah ini StartEvent
            event_elem = act.find(_xpdl("Event"))
            if event_elem is None:
                event_elem = act.find("Event")
            if event_elem is None:
                continue

            start_elem = event_elem.find(_xpdl("StartEvent"))
            if start_elem is None:
                start_elem = event_elem.find("StartEvent")
            if start_elem is None:
                continue

            # Ini adalah boundary event jika ada atribut IsAttached="true"
            # StartEvent tidak punya IsAttached, hanya IntermediateEvent
            act_id   = act.attrib.get("Id", "") or act.attrib.get("id", "")
            act_name = act.attrib.get("Name", "") or None

            if not act_id or act_id in seen_ids:
                continue
            seen_ids.add(act_id)

            sub_type = _resolve_start_subtype(start_elem)

            # incoming / outgoing dari transition index
            tr_info  = tr_idx.get(act_id, {})
            incoming = []          # startEvent selalu [] — titik awal
            outgoing = tr_info.get("outgoing", [])

            # documentation
            doc_elem = act.find(_xpdl("Documentation"))
            if doc_elem is None:
                doc_elem = act.find("Documentation")
            documentation = doc_elem.text.strip() if (doc_elem is not None and doc_elem.text) else None

            # extensionElements
            ext = build_extension_elements(act, definitions)

            # position
            bounds = None
            if shape_index:
                entry = shape_index.get(act_id)
                if entry:
                    bounds = entry.get("bounds")

            # lane_id
            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(act_id, shape_index, lanes)

            results.append({
                "id":      act_id,
                "name":    act_name,
                "type":    "startEvent",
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


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_start_events_all(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None
) -> dict:
    return {
        "startEvent": parse_start_events(
            root, definitions, lanes, shape_index, called_process_ids
        )
    }
