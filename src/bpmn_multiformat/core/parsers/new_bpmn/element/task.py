"""
task.py
=======
Parser untuk semua varian Task BPMN.

Logika type & subType
---------------------
- type   : selalu "task" (tetap, sesuai plan)
- subType: nama tag XML itu sendiri (bukan dari child *Definition tags)

  Semua tag yang ditangani:
    task              → None Task
    userTask          → User Task
    serviceTask       → Service Task
    receiveTask       → Receive Task
    sendTask          → Send Task
    scriptTask        → Script Task
    manualTask        → Manual Task
    businessRuleTask  → Business Rule Task

  (callActivity termasuk subProcess, bukan task — ditangani di subprocess.py)

incoming / outgoing
-------------------
Diambil dari child <incoming> / <outgoing> tags seperti biasa.

isForCompensation
-----------------
Task dengan atribut `isForCompensation="true"` adalah compensation handler
yang terhubung ke boundaryEvent via association. Task ini tetap diparse
dan `subType`-nya tetap sesuai nama tagnya. Informasi `isForCompensation`
tidak disertakan di JSON output karena tidak ada di plan.
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

_NS_BPMN = "http://www.omg.org/spec/BPMN/20100524/MODEL"

# Semua tag task yang valid (lowercase lokal name)
_TASK_TAGS = {
    "task",
    "usertask",
    "servicetask",
    "receivetask",
    "sendtask",
    "scripttask",
    "manualtask",
    "businessruletask",
}

def _bpmn(tag: str) -> str:
    return "{%s}%s" % (_NS_BPMN, tag)

def _local(tag: str) -> str:
    """Ambil local name dari qualified tag."""
    return tag.split("}")[-1] if "}" in tag else tag


# ─────────────────────────────────────────────────────────────
# PARSE TASKS
# ─────────────────────────────────────────────────────────────

def parse_tasks(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse semua task dari seluruh dokumen (termasuk di dalam subProcess).

    Parameters
    ----------
    root        : root element <definitions>
    definitions : hasil parse_extended_attribute_definitions dari collaboration
    lanes       : list lane dict dari parse_lanes
    shape_index : hasil build_shape_index

    Returns
    -------
    list of dict dengan schema:
    {
        "id": str,
        "name": str,
        "type": "task",          ← selalu "task"
        "subType": str,          ← nama tag XML asli (task/userTask/serviceTask/...)
        "incoming": [str],
        "outgoing": [str],
        "documentation": str,
        "extensionElements": {...},
        "position": {"bounds": {...} | None},
        "properties": {
            "pool_processRef": str,
            "lane_id": str | None,
            "label": str | None
        }
    }

    Notes
    -----
    - Task yang di-skip: callActivity (ini subProcess, dihandle di subprocess.py)
    - Task dengan isForCompensation="true" tetap di-parse normal
    """
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

    results: List[dict] = []
    seen_ids: set = set()

    for process in root.findall(_bpmn("process")):
        process_id = process.attrib.get("id", "")
        # Skip process yang di-call oleh callActivity (pola Bonita)
        if called_process_ids and process_id in called_process_ids:
            continue
        for el in process:  # hanya direct children — TIDAK rekursif ke subProcess
            local_tag = _local(el.tag)
            if local_tag.lower() not in _TASK_TAGS:
                continue

            el_id   = el.attrib.get("id", "")
            el_name = el.attrib.get("name", "") or None

            if not el_id or el_id in seen_ids:
                continue
            seen_ids.add(el_id)

            # subType = nama tag asli (camelCase)
            sub_type = local_tag

            # incoming / outgoing
            incoming = [
                e.text.strip()
                for e in el.findall(_bpmn("incoming"))
                if e.text and e.text.strip()
            ]
            outgoing = [
                e.text.strip()
                for e in el.findall(_bpmn("outgoing"))
                if e.text and e.text.strip()
            ]

            # documentation
            doc_elem = el.find(_bpmn("documentation"))
            documentation = None
            if doc_elem is not None and doc_elem.text:
                documentation = doc_elem.text.strip()

            # extensionElements
            ext = build_extension_elements(el, definitions)

            # position
            bounds = None
            if shape_index:
                entry = shape_index.get(el_id)
                if entry:
                    bounds = entry.get("bounds")

            # lane_id
            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(el_id, shape_index, lanes)

            results.append({
                "id":      el_id,
                "name":    el_name,
                "type":    "task",
                "subType": sub_type,
                "incoming": incoming,
                "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           el_name,
                }
            })

    return results


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_tasks_all(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> dict:
    """
    Entry point wrapper.

    Returns
    -------
    dict
        {"task": [...]}
    """
    return {
        "task": parse_tasks(
            root, definitions, lanes, shape_index, called_process_ids
        )
    }
