"""
intermediateEvent.py
====================
Parser untuk semua varian <intermediateThrowEvent> dan <intermediateCatchEvent> BPMN.

Logika type
-----------
type mengikuti nama tag XML:
  "intermediateThrowEvent"   ← <intermediateThrowEvent>
  "intermediateCatchEvent"   ← <intermediateCatchEvent>

Logika subType
--------------
Ditentukan dari child *EventDefinition tags.

Untuk intermediateThrowEvent (tidak ada parallelMultiple):
  0 definitions → "none"
  1 definition  → local name tag (e.g. "messageEventDefinition")
  >1 definitions → "multipleEventDefinition"

Untuk intermediateCatchEvent (ADA parallelMultiple):
  0 definitions → "none"
  1 definition  → local name tag (e.g. "timerEventDefinition")
  >1 definitions + parallelMultiple="true" → "parallelMultipleEventDefinition"
  >1 definitions                           → "multipleEventDefinition"

Varian intermediateThrowEvent:
  none
  messageEventDefinition
  escalationEventDefinition
  compensateEventDefinition
  signalEventDefinition
  linkEventDefinition
  multipleEventDefinition

Varian intermediateCatchEvent:
  none (tidak ada di BPMN standar, tapi tetap di-handle)
  messageEventDefinition
  timerEventDefinition
  errorEventDefinition
  signalEventDefinition
  conditionalEventDefinition
  parallelMultipleEventDefinition   → >1 defs + parallelMultiple="true"
  multipleEventDefinition           → >1 defs

incoming / outgoing
-------------------
Keduanya diambil dari child <incoming> / <outgoing> tags.
Berbeda dengan startEvent (incoming selalu []) dan endEvent (outgoing selalu []),
intermediate event bisa memiliki keduanya.
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

_NS_BPMN = "http://www.omg.org/spec/BPMN/20100524/MODEL"

def _bpmn(tag: str) -> str:
    return "{%s}%s" % (_NS_BPMN, tag)

def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


# ─────────────────────────────────────────────────────────────
# HELPER: tentukan subType berdasarkan definitions + parallelMultiple flag
# ─────────────────────────────────────────────────────────────

def _resolve_subtype(element: ET.Element, allow_parallel: bool = False) -> str:
    """
    Tentukan subType dari child *EventDefinition tags.

    Parameters
    ----------
    element         : XML element (<intermediateThrowEvent> atau <intermediateCatchEvent>)
    allow_parallel  : True untuk intermediateCatchEvent (cek parallelMultiple attr)

    Rules:
      0 definitions → "none"
      1 definition  → local name tag
      >1 definitions + allow_parallel + parallelMultiple="true" → "parallelMultipleEventDefinition"
      >1 definitions → "multipleEventDefinition"
    """
    definitions = [
        child for child in element
        if _local(child.tag).endswith("EventDefinition")
    ]
    count = len(definitions)

    if count == 0:
        return "none"
    elif count == 1:
        return _local(definitions[0].tag)
    else:
        if allow_parallel and element.attrib.get("parallelMultiple", "").lower() == "true":
            return "parallelMultipleEventDefinition"
        return "multipleEventDefinition"


# ─────────────────────────────────────────────────────────────
# PARSE SATU EVENT ELEMENT
# ─────────────────────────────────────────────────────────────

def _parse_single(
    el: ET.Element,
    element_type: str,
    definitions: Dict[str, dict],
    shape_index: Optional[Dict[str, dict]],
    lanes: Optional[List[dict]],
    process_map: Dict[str, str]
) -> Optional[dict]:
    """Parse satu <intermediateThrowEvent> atau <intermediateCatchEvent> menjadi dict."""
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

    el_id   = el.attrib.get("id", "")
    el_name = el.attrib.get("name", "") or None

    if not el_id:
        return None

    # allow_parallel hanya untuk intermediateCatchEvent
    allow_parallel = (element_type == "intermediateCatchEvent")
    sub_type = _resolve_subtype(el, allow_parallel=allow_parallel)

    # incoming dan outgoing dari child tags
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

    # pool & lane
    process_id = process_map.get(el_id, "")
    lane_id = None
    if lanes and shape_index:
        lane_id = find_lane_for_object(el_id, shape_index, lanes)

    return {
        "id":      el_id,
        "name":    el_name,
        "type":    element_type,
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
    }


# ─────────────────────────────────────────────────────────────
# MAIN PARSE FUNCTION
# ─────────────────────────────────────────────────────────────

def parse_intermediate_events(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse semua <intermediateThrowEvent> dan <intermediateCatchEvent>
    dari seluruh <process> (termasuk di dalam subProcess).

    Returns
    -------
    list of dict (campuran Throw dan Catch, berurutan sesuai dokumen)
    """
    results: List[dict] = []
    seen_ids: set = set()

    for process in root.findall(_bpmn("process")):
        process_id = process.attrib.get("id", "")
        # Skip process yang di-call oleh callActivity (pola Bonita)
        if called_process_ids and process_id in called_process_ids:
            continue
        # Bangun process_map lokal hanya untuk process ini
        process_map: Dict[str, str] = {}
        for child in process:  # direct children saja
            child_id = child.attrib.get("id")
            if child_id:
                process_map[child_id] = process_id

        for el in process:  # hanya direct children — TIDAK rekursif ke subProcess
            local_tag = _local(el.tag)
            if local_tag not in ("intermediateThrowEvent", "intermediateCatchEvent"):
                continue

            el_id = el.attrib.get("id", "")
            if not el_id or el_id in seen_ids:
                continue
            seen_ids.add(el_id)

            item = _parse_single(
                el,
                element_type=local_tag,
                definitions=definitions,
                shape_index=shape_index,
                lanes=lanes,
                process_map=process_map
            )
            if item:
                results.append(item)

    return results


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_intermediate_events_all(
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
        {"intermediateEvent": [...]}
    """
    return {
        "intermediateEvent": parse_intermediate_events(
            root, definitions, lanes, shape_index, called_process_ids
        )
    }
