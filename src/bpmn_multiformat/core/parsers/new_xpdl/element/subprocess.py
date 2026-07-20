"""
subprocess.py  (new_xpdl)
=========================
Parser untuk SubProcess XPDL (Bizagi).

Dua jenis subprocess di XPDL:
  1. BlockActivity (inline): <Activity><BlockActivity ActivitySetId="...">
     → Cari <ActivitySet Id="..."> yang sesuai, parse isinya sebagai hierarchy
     → subType: "subProcess"

  2. SubFlow (callActivity): <Activity><Implementation><SubFlow Id="...">
     → SubFlow.Id adalah referensi ke process lain (bisa file eksternal)
     → subType: "callActivity"

Boundary Event:
  <Activity><Event><IntermediateEvent IsAttached="true" Target="...">
  → Target menunjuk ke Activity Id dari subprocess
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Set

_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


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


# ─────────────────────────────────────────────────────────────
# HELPER: parse boundary events attached ke suatu activity
# ─────────────────────────────────────────────────────────────

def _parse_boundary_events(
    activities_elem: ET.Element,
    sp_id: str,
    definitions: Dict[str, dict],
    shape_index: Optional[Dict[str, dict]],
    tr_idx: Dict[str, Dict[str, List[str]]]
) -> List[dict]:
    """
    Cari semua <Activity><Event><IntermediateEvent IsAttached="true" Target=sp_id>.
    """
    from .extendedAttribute import build_extension_elements

    _TRIGGER_MAP = {
        "none": "none", "message": "messageEventDefinition",
        "timer": "timerEventDefinition", "error": "errorEventDefinition",
        "signal": "signalEventDefinition", "compensation": "compensateEventDefinition",
        "conditional": "conditionalEventDefinition", "escalation": "escalationEventDefinition",
        "cancel": "cancelEventDefinition", "link": "linkEventDefinition",
        "multiple": "multipleEventDefinition",
    }

    results: List[dict] = []
    for act in activities_elem:
        if _local(act.tag) != "Activity":
            continue
        event_elem = act.find(_xpdl("Event"))
        if event_elem is None:
            event_elem = act.find("Event")
        if event_elem is None:
            continue
        ie = event_elem.find(_xpdl("IntermediateEvent"))
        if ie is None:
            ie = event_elem.find("IntermediateEvent")
        if ie is None:
            continue
        if ie.attrib.get("IsAttached", "false").lower() != "true":
            continue
        if ie.attrib.get("Target", "") != sp_id:
            continue

        be_id   = act.attrib.get("Id", "") or act.attrib.get("id", "")
        be_name = act.attrib.get("Name", "") or None
        trigger = ie.attrib.get("Trigger", "None").lower()
        sub_type = _TRIGGER_MAP.get(trigger, "none")

        tr_info = tr_idx.get(be_id, {})
        outgoing = tr_info.get("outgoing", [])

        ext = build_extension_elements(act, definitions)
        bounds = None
        if shape_index:
            entry = shape_index.get(be_id)
            if entry:
                bounds = entry.get("bounds")

        results.append({
            "id":      be_id,
            "name":    be_name,
            "type":    "boundaryEvent",
            "subType": sub_type,
            "outgoing": outgoing,
            "extensionElements": ext,
            "position": {"bounds": bounds},
        })
    return results


# ─────────────────────────────────────────────────────────────
# HIERARCHY BUILDER: dari ActivitySet (inline BlockActivity)
# ─────────────────────────────────────────────────────────────

def _build_activityset_hierarchy(
    activity_set: ET.Element,
    definitions: Dict[str, dict],
    shape_index: Optional[Dict[str, dict]] = None
) -> dict:
    """
    Parse konten <ActivitySet> sebagai hierarchy subprocess.
    Struktur output identik dengan BPMN _build_inline_hierarchy.
    """
    from .extendedAttribute import build_extension_elements
    from .helper import build_overview

    _TRIGGER_MAP = {
        "none": "none", "message": "messageEventDefinition",
        "timer": "timerEventDefinition", "error": "errorEventDefinition",
        "signal": "signalEventDefinition", "compensation": "compensateEventDefinition",
        "conditional": "conditionalEventDefinition", "escalation": "escalationEventDefinition",
        "cancel": "cancelEventDefinition", "link": "linkEventDefinition",
        "terminate": "terminateEventDefinition", "multiple": "multipleEventDefinition",
    }
    _RESULT_MAP = {
        "none": "none", "message": "messageEventDefinition", "error": "errorEventDefinition",
        "signal": "signalEventDefinition", "compensation": "compensateEventDefinition",
        "cancel": "cancelEventDefinition", "terminate": "terminateEventDefinition",
        "escalation": "escalationEventDefinition", "multiple": "multipleEventDefinition",
    }
    _GW_MAP = {
        "": "exclusiveGateway", "parallel": "parallelGateway",
        "inclusive": "inclusiveGateway", "complex": "complexGateway",
    }

    startevent = []; endevent = []; intermediateevent = []
    gateway = []; task = []; subprocess_list = []
    seq_flows = []; associations = []; data_objects = []
    data_stores = []; annotations = []

    # Bangun transition index dari ActivitySet
    tr_idx = _build_transition_index(activity_set)

    activities_elem = activity_set.find(_xpdl("Activities"))
    if activities_elem is None:
        activities_elem = activity_set.find("Activities")

    if activities_elem is not None:
        for act in activities_elem:
            if _local(act.tag) != "Activity":
                continue
            cid   = act.attrib.get("Id", "") or act.attrib.get("id", "")
            cname = act.attrib.get("Name", "") or None
            ext   = build_extension_elements(act, definitions)
            doc_el = act.find(_xpdl("Documentation")) or act.find("Documentation")
            documentation = doc_el.text.strip() if (doc_el is not None and doc_el.text) else None
            bounds = shape_index.get(cid, {}).get("bounds") if shape_index and cid else None
            tr_info  = tr_idx.get(cid, {})
            incoming = tr_info.get("incoming", [])
            outgoing = tr_info.get("outgoing", [])

            # Detect type
            event_elem = act.find(_xpdl("Event")) or act.find("Event")
            route_elem = act.find(_xpdl("Route")) or act.find("Route")
            block_elem = act.find(_xpdl("BlockActivity")) or act.find("BlockActivity")
            impl_elem  = act.find(_xpdl("Implementation")) or act.find("Implementation")

            if event_elem is not None:
                se = event_elem.find(_xpdl("StartEvent")) or event_elem.find("StartEvent")
                ee = event_elem.find(_xpdl("EndEvent")) or event_elem.find("EndEvent")
                ie = event_elem.find(_xpdl("IntermediateEvent")) or event_elem.find("IntermediateEvent")
                if se is not None:
                    trigger = se.attrib.get("Trigger", "None").lower()
                    startevent.append({"id": cid, "name": cname, "type": "startEvent",
                        "subType": _TRIGGER_MAP.get(trigger, "none"),
                        "incoming": [], "outgoing": outgoing, "documentation": documentation,
                        "extensionElements": ext, "position": {"bounds": bounds},
                        "properties": {"pool_processRef": None, "lane_id": None, "label": cname}})
                elif ee is not None:
                    result = ee.attrib.get("Result", "None").lower()
                    endevent.append({"id": cid, "name": cname, "type": "endEvent",
                        "subType": _RESULT_MAP.get(result, "none"),
                        "incoming": incoming, "outgoing": [], "documentation": documentation,
                        "extensionElements": ext, "position": {"bounds": bounds},
                        "properties": {"pool_processRef": None, "lane_id": None, "label": cname}})
                elif ie is not None and ie.attrib.get("IsAttached", "false").lower() != "true":
                    trigger = ie.attrib.get("Trigger", "None").lower()
                    intermediateevent.append({"id": cid, "name": cname, "type": "intermediateEvent",
                        "subType": _TRIGGER_MAP.get(trigger, "none"),
                        "incoming": incoming, "outgoing": outgoing, "documentation": documentation,
                        "extensionElements": ext, "position": {"bounds": bounds},
                        "properties": {"pool_processRef": None, "lane_id": None, "label": cname}})
            elif route_elem is not None:
                gtype = route_elem.attrib.get("GatewayType", "").strip().lower()
                gateway.append({"id": cid, "name": cname, "type": "gateway",
                    "subType": _GW_MAP.get(gtype, "exclusiveGateway"),
                    "incoming": incoming, "outgoing": outgoing, "documentation": documentation,
                    "extensionElements": ext, "position": {"bounds": bounds},
                    "properties": {"pool_processRef": None, "lane_id": None, "label": cname}})
            elif block_elem is not None:
                subprocess_list.append({"id": cid, "name": cname, "type": "subProcess",
                    "subType": "subProcess", "incoming": incoming, "outgoing": outgoing,
                    "documentation": documentation, "extensionElements": ext,
                    "calledElement": None, "hierarchy": None, "boundaryEvent": [],
                    "position": {"bounds": bounds},
                    "properties": {"pool_processRef": None, "lane_id": None, "label": cname}})
            elif impl_elem is not None:
                sub_flow = impl_elem.find(_xpdl("SubFlow")) or impl_elem.find("SubFlow")
                if sub_flow is not None:
                    called_id = sub_flow.attrib.get("Id", "") or None
                    subprocess_list.append({"id": cid, "name": cname, "type": "subProcess",
                        "subType": "callActivity", "incoming": incoming, "outgoing": outgoing,
                        "documentation": documentation, "extensionElements": ext,
                        "calledElement": called_id, "hierarchy": None, "boundaryEvent": [],
                        "position": {"bounds": bounds},
                        "properties": {"pool_processRef": None, "lane_id": None, "label": cname}})
                else:
                    task.append({"id": cid, "name": cname, "type": "task", "subType": "task",
                        "incoming": incoming, "outgoing": outgoing, "documentation": documentation,
                        "extensionElements": ext, "position": {"bounds": bounds},
                        "properties": {"pool_processRef": None, "lane_id": None, "label": cname}})
            else:
                task.append({"id": cid, "name": cname, "type": "task", "subType": "task",
                    "incoming": incoming, "outgoing": outgoing, "documentation": documentation,
                    "extensionElements": ext, "position": {"bounds": bounds},
                    "properties": {"pool_processRef": None, "lane_id": None, "label": cname}})

    # Sequence flows dari ActivitySet Transitions
    trans_elem = activity_set.find(_xpdl("Transitions")) or activity_set.find("Transitions")
    if trans_elem is not None:
        for tr in trans_elem:
            if _local(tr.tag) != "Transition":
                continue
            tr_id  = tr.attrib.get("Id", "") or tr.attrib.get("id", "")
            fr     = tr.attrib.get("From", "")
            to     = tr.attrib.get("To", "")
            tr_name = tr.attrib.get("Name", "") or None
            ext_tr = build_extension_elements(tr, definitions)
            seq_flows.append({"id": tr_id, "name": tr_name, "type": "sequenceFlow",
                "subType": "none",
                "incoming": [fr] if fr else [], "outgoing": [to] if to else [],
                "documentation": None, "extensionElements": ext_tr,
                "position": {"waypoints": [], "bounds": None},
                "properties": {"pool_processRef": None, "lane_id": None, "label": tr_name}})

    _result_tmp = {
        "flowObjects": {"startEvent": startevent, "endEvent": endevent,
                        "intermediateEvent": intermediateevent, "gateway": gateway,
                        "task": task, "subprocess": subprocess_list},
        "artifacts":   {"dataObject": data_objects, "dataStore": data_stores, "annotation": annotations},
        "connector":   {"sequenceFlows": seq_flows, "association": associations, "messageFlows": []},
        "swimlanes":   None,
    }

    return {
        "metadata":    None,
        "overview":    build_overview(_result_tmp),
        "flowObjects": _result_tmp["flowObjects"],
        "artifacts":   _result_tmp["artifacts"],
        "connector":   _result_tmp["connector"],
        "swimlanes":   _result_tmp["swimlanes"],
    }


# ─────────────────────────────────────────────────────────────
# PARSE SUBPROCESSES (top-level)
# ─────────────────────────────────────────────────────────────

def parse_subprocesses(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None,
    sibling_roots: Optional[List[ET.Element]] = None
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

        # Build ActivitySet index untuk proses ini
        actset_index: Dict[str, ET.Element] = {}
        act_sets = wp.find(_xpdl("ActivitySets"))
        if act_sets is None:
            act_sets = wp.find("ActivitySets")
        if act_sets is not None:
            for aset in act_sets:
                if _local(aset.tag) == "ActivitySet":
                    aset_id = aset.attrib.get("Id", "") or aset.attrib.get("id", "")
                    if aset_id:
                        actset_index[aset_id] = aset

        tr_idx = _build_transition_index(wp)

        activities_elem = wp.find(_xpdl("Activities"))
        if activities_elem is None:
            activities_elem = wp.find("Activities")
        if activities_elem is None:
            continue

        for act in activities_elem:
            if _local(act.tag) != "Activity":
                continue

            act_id   = act.attrib.get("Id", "") or act.attrib.get("id", "")
            act_name = act.attrib.get("Name", "") or None

            # Cek BlockActivity (inline subprocess)
            block_elem = act.find(_xpdl("BlockActivity"))
            if block_elem is None:
                block_elem = act.find("BlockActivity")

            # Cek SubFlow (callActivity)
            impl_elem = act.find(_xpdl("Implementation"))
            if impl_elem is None:
                impl_elem = act.find("Implementation")
            sub_flow = None
            if impl_elem is not None:
                sub_flow = impl_elem.find(_xpdl("SubFlow"))
                if sub_flow is None:
                    sub_flow = impl_elem.find("SubFlow")

            if block_elem is None and sub_flow is None:
                continue

            if not act_id or act_id in seen_ids:
                continue
            seen_ids.add(act_id)

            tr_info  = tr_idx.get(act_id, {})
            incoming = tr_info.get("incoming", [])
            outgoing = tr_info.get("outgoing", [])

            doc_elem = act.find(_xpdl("Documentation")) or act.find("Documentation")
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

            # Boundary events melekat pada subprocess ini
            boundary_events = _parse_boundary_events(
                activities_elem, act_id, definitions, shape_index, tr_idx
            )

            if block_elem is not None:
                # Inline subprocess (BlockActivity)
                aset_id = block_elem.attrib.get("ActivitySetId", "") or act_id
                aset_elem = actset_index.get(aset_id)
                hierarchy = _build_activityset_hierarchy(aset_elem, definitions, shape_index) if aset_elem is not None else None
                called_element = None
                sub_type = "subProcess"
            else:
                # CallActivity (SubFlow)
                called_id = sub_flow.attrib.get("Id", "") or None
                called_element = called_id
                sub_type = "callActivity"

                # Coba resolve hierarchy dari sibling roots (file XPDL eksternal)
                hierarchy = None
                if called_id and sibling_roots:
                    hierarchy = _build_external_hierarchy(called_id, sibling_roots)

            results.append({
                "id":      act_id,
                "name":    act_name,
                "type":    "subProcess",
                "subType": sub_type,
                "incoming": incoming,
                "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "calledElement": called_element,
                "hierarchy": hierarchy,
                "boundaryEvent": boundary_events,
                "position": {"bounds": bounds},
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           act_name,
                }
            })

    return results


def _build_external_hierarchy(
    called_id: str,
    sibling_roots: List[ET.Element]
) -> Optional[dict]:
    """
    Cari WorkflowProcess di sibling XPDL roots dengan Id == called_id.
    """
    for ext_root in sibling_roots:
        wfps = ext_root.find(_xpdl("WorkflowProcesses")) or ext_root.find("WorkflowProcesses")
        if wfps is None:
            continue
        for wp in wfps:
            if _local(wp.tag) != "WorkflowProcess":
                continue
            if wp.attrib.get("Id", "") == called_id or wp.attrib.get("id", "") == called_id:
                from ..parser import parse_from_etree_internal
                return parse_from_etree_internal(ext_root, filename="external.xpdl",
                                                  sibling_roots=sibling_roots)
    return None


def parse_subprocesses_all(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None,
    sibling_roots: Optional[List[ET.Element]] = None
) -> dict:
    return {
        "subprocess": parse_subprocesses(
            root, definitions, lanes, shape_index,
            called_process_ids=called_process_ids,
            sibling_roots=sibling_roots
        )
    }
