"""
endEvent.py
===========
Parser untuk semua varian <endEvent> BPMN.

Logika subType
--------------
Ditentukan dari child *EventDefinition tags (sama dengan startEvent,
TAPI endEvent tidak punya parallelMultiple):

  - Tidak ada definition  → "none"
  - 1 definition          → local name tag tersebut
  - > 1 definitions       → "multipleEventDefinition"
  
  (endEvent tidak punya parallelMultiple="true", jadi tidak perlu dicek)

Semua varian yang didukung:
  none                       → tidak ada child *Definition
  terminateEventDefinition   → Terminate End
  messageEventDefinition     → Message End
  signalEventDefinition      → Signal End
  compensateEventDefinition  → Compensate End
  escalationEventDefinition  → Escalation End
  errorEventDefinition       → Error End
  cancelEventDefinition      → Cancel End (hanya bisa di dalam transaction)
  multipleEventDefinition    → > 1 definition

incoming
--------
Diambil dari child <incoming> tags.

outgoing
--------
endEvent SELALU memiliki outgoing = [] karena ini titik akhir proses.
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

_NS_BPMN = "http://www.omg.org/spec/BPMN/20100524/MODEL"

def _bpmn(tag: str) -> str:
    return "{%s}%s" % (_NS_BPMN, tag)

def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


# ─────────────────────────────────────────────────────────────
# HELPER: tentukan subType dari child definition tags
# ─────────────────────────────────────────────────────────────

def _resolve_subtype(element: ET.Element) -> str:
    """
    Tentukan subType endEvent berdasarkan child *EventDefinition tags.

    Rules:
      0 definitions → "none"
      1 definition  → local name tag (e.g. "terminateEventDefinition")
      >1 definitions → "multipleEventDefinition"
      
    Notes
    -----
    endEvent tidak memiliki parallelMultiple, berbeda dengan startEvent.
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
        return "multipleEventDefinition"


# ─────────────────────────────────────────────────────────────
# PARSE END EVENTS
# ─────────────────────────────────────────────────────────────

def parse_end_events(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse semua <endEvent> dari seluruh <process> (termasuk di dalam subProcess).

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
        "type": "endEvent",
        "subType": str,       ← lihat _resolve_subtype()
        "incoming": [str],    ← dari child <incoming>
        "outgoing": [],       ← selalu kosong
        "documentation": str,
        "extensionElements": {...},
        "position": {"bounds": {"x", "y", "width", "height"} | None},
        "properties": {
            "pool_processRef": str,
            "lane_id": str | None,
            "label": str | None
        }
    }

    Notes
    -----
    - endEvent bisa ada di dalam <process> MAUPUN di dalam <subProcess>.
      Kita scan SEMUA level dengan root.iter() agar menangkap keduanya.
    - outgoing selalu [] sesuai definisi BPMN (end event = titik akhir).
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
        for ee in process:  # hanya direct children — TIDAK rekursif ke subProcess
            if _local(ee.tag).lower() != "endevent":
                continue

            ee_id   = ee.attrib.get("id", "")
            ee_name = ee.attrib.get("name", "") or None

            if not ee_id or ee_id in seen_ids:
                continue
            seen_ids.add(ee_id)

            # subType dari child definition tags
            sub_type = _resolve_subtype(ee)

            # incoming (dari child <incoming>)
            incoming = [
                el.text.strip()
                for el in ee.findall(_bpmn("incoming"))
                if el.text and el.text.strip()
            ]

            # documentation
            doc_elem = ee.find(_bpmn("documentation"))
            documentation = None
            if doc_elem is not None and doc_elem.text:
                documentation = doc_elem.text.strip()

            # extensionElements
            ext = build_extension_elements(ee, definitions)

            # position (bounds from shape_index)
            bounds = None
            if shape_index:
                entry = shape_index.get(ee_id)
                if entry:
                    bounds = entry.get("bounds")
            position = {"bounds": bounds}

            # lane_id
            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(ee_id, shape_index, lanes)

            results.append({
                "id":      ee_id,
                "name":    ee_name,
                "type":    "endEvent",
                "subType": sub_type,
                "incoming": incoming,
                "outgoing": [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": position,
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           ee_name,
                }
            })

    return results


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_end_events_all(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> dict:
    """
    Entry point wrapper untuk konsistensi dengan parser lain.

    Returns
    -------
    dict
        {"endEvent": [...]}
    """
    return {
        "endEvent": parse_end_events(
            root, definitions, lanes, shape_index, called_process_ids
        )
    }
