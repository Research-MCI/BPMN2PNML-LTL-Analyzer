"""
task.py  (new_xpdl)
====================
Parser untuk Task XPDL (Bizagi).

Activity adalah Task jika:
  - Punya <Implementation><Task /> — task biasa
  - Tidak punya child khusus lain (Event, Route, BlockActivity, SubFlow)

XPDL tidak membedakan userTask/serviceTask/dll. seperti BPMN.
Semua task di XPDL adalah "task" generic.

subType = "task" (selalu)
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Set

_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


# Tag yang menandai activity BUKAN task biasa
_NON_TASK_INDICATORS = {
    "event",           # StartEvent, EndEvent, IntermediateEvent
    "route",           # Gateway
    "blockactivity",   # SubProcess inline
}

# Tag di dalam Implementation yang menandai bukan task biasa
_NON_TASK_IMPL = {
    "subflow",  # callActivity / SubFlow
    # "task" adalah task biasa
}

# Pemetaan child tag di dalam <Task> → subType BPMN
_TASK_SUBTYPE_MAP = {
    "taskuser":         "userTask",
    "taskservice":      "serviceTask",
    "taskreceive":      "receiveTask",
    "tasksend":         "sendTask",
    "taskscript":       "scriptTask",
    "taskmanual":       "manualTask",
    "taskbusinessrule": "businessRuleTask",
}


def _get_task_subtype(act_elem: ET.Element) -> str:
    """
    Cek child tag di dalam <Implementation><Task> untuk menentukan subtype.
    Contoh: <TaskUser /> → "userTask", <TaskService /> → "serviceTask".
    """
    impl = act_elem.find(_xpdl("Implementation"))
    if impl is None:
        impl = act_elem.find("Implementation")
    if impl is None:
        return "task"

    task_elem = impl.find(_xpdl("Task"))
    if task_elem is None:
        task_elem = impl.find("Task")
    if task_elem is None:
        return "task"

    for child in task_elem:
        loc = _local(child.tag).lower()
        if loc in _TASK_SUBTYPE_MAP:
            return _TASK_SUBTYPE_MAP[loc]

    return "task"


def _is_task(act_elem: ET.Element) -> bool:
    """
    Tentukan apakah <Activity> ini adalah Task biasa.

    Rules (urutan pemeriksaan):
    1. Jika punya <Event> → bukan task (Event)
    2. Jika punya <Route> → bukan task (Gateway)
    3. Jika punya <BlockActivity> → bukan task (SubProcess inline)
    4. Jika punya <Implementation><SubFlow> → bukan task (callActivity)
    5. Jika punya <Implementation><Task> → task ✓
    6. Tidak punya Implementation sama sekali → task ✓ (default)
    """
    for child in act_elem:
        loc = _local(child.tag).lower()
        if loc in _NON_TASK_INDICATORS:
            return False

    # Cek Implementation
    impl = act_elem.find(_xpdl("Implementation"))
    if impl is None:
        impl = act_elem.find("Implementation")

    if impl is not None:
        for child in impl:
            loc = _local(child.tag).lower()
            if loc in _NON_TASK_IMPL:
                return False
        # Implementation ada dan tidak ada SubFlow → task
        return True

    # Tidak ada Implementation sama sekali — cek apakah ada child penting lain
    # Jika ada DataInputOutputs, Loop, Performers dll. tapi tidak ada Event/Route → task
    return True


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


def parse_tasks(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None
) -> List[dict]:
    """
    Parse semua Task dari <WorkflowProcess><Activities>.
    Hanya top-level activities (bukan ActivitySet).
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

            if not _is_task(act):
                continue

            act_id   = act.attrib.get("Id", "") or act.attrib.get("id", "")
            act_name = act.attrib.get("Name", "") or None

            if not act_id or act_id in seen_ids:
                continue
            seen_ids.add(act_id)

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
                "type":    "task",
                "subType": _get_task_subtype(act),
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


def parse_tasks_all(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None
) -> dict:
    return {
        "task": parse_tasks(
            root, definitions, lanes, shape_index, called_process_ids
        )
    }
