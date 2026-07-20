"""
startEvent.py
=============
Parser untuk semua varian <startEvent> BPMN.

Logika subType
--------------
Ditentukan dari child *EventDefinition tags:

  - Tidak ada definition       → "none"
  - 1 definition               → local name tag tersebut (e.g. "messageEventDefinition")
  - > 1 definitions, parallelMultiple="true"  → "parallelMultipleEventDefinition"
  - > 1 definitions, tanpa parallelMultiple   → "multipleEventDefinition"

Semua varian yang didukung:
  none                    → tidak ada child *Definition
  messageEventDefinition
  signalEventDefinition
  timerEventDefinition
  conditionalEventDefinition
  escalationEventDefinition
  compensateEventDefinition
  errorEventDefinition
  multipleEventDefinition          → > 1 definition, no parallelMultiple
  parallelMultipleEventDefinition  → > 1 definition, parallelMultiple="true"

incoming
--------
startEvent SELALU memiliki incoming = [] karena ini titik awal proses.
Walaupun di XML ada tag <incoming>, kita ABAIKAN dan tetap kembalikan [].

outgoing
--------
Diambil dari child <outgoing> tags.

PENTING (Bug 2 fix)
-------------------
Hanya mengambil startEvent yang merupakan direct children dari <process>.
startEvent yang ada di dalam <subProcess> TIDAK diambil di sini —
mereka ditangani oleh subprocess._build_inline_hierarchy().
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
    Tentukan subType startEvent berdasarkan child *EventDefinition tags.

    Rules:
      0 definitions → "none"
      1 definition  → local name tag (e.g. "messageEventDefinition")
      >1 definitions + parallelMultiple="true" → "parallelMultipleEventDefinition"
      >1 definitions                           → "multipleEventDefinition"
    """
    defs = [
        child for child in element
        if _local(child.tag).endswith("EventDefinition")
    ]

    count = len(defs)

    if count == 0:
        return "none"
    elif count == 1:
        return _local(defs[0].tag)
    else:
        if element.attrib.get("parallelMultiple", "").lower() == "true":
            return "parallelMultipleEventDefinition"
        return "multipleEventDefinition"


# ─────────────────────────────────────────────────────────────
# PARSE START EVENTS
# ─────────────────────────────────────────────────────────────

def parse_start_events(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse <startEvent> HANYA dari direct children setiap <process>.
    Element di dalam <subProcess> TIDAK diambil di sini
    (mereka ditangani oleh subprocess._build_inline_hierarchy).

    Parameters
    ----------
    root        : root element <definitions>
    definitions : hasil parse_extended_attribute_definitions dari collaboration
    lanes       : list lane dict dari parse_lanes
    shape_index : hasil build_shape_index

    Returns
    -------
    list of dict dengan schema sesuai output_standart.json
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
        for se in process:  # hanya direct children — TIDAK rekursif ke subProcess
            if _local(se.tag).lower() != "startevent":
                continue

            se_id   = se.attrib.get("id", "")
            se_name = se.attrib.get("name", "") or None

            if not se_id or se_id in seen_ids:
                continue
            seen_ids.add(se_id)

            # subType dari child definition tags
            sub_type = _resolve_subtype(se)

            # outgoing (dari child <outgoing>)
            outgoing = [
                el.text.strip()
                for el in se.findall(_bpmn("outgoing"))
                if el.text and el.text.strip()
            ]

            # documentation
            doc_elem = se.find(_bpmn("documentation"))
            documentation = None
            if doc_elem is not None and doc_elem.text:
                documentation = doc_elem.text.strip()

            # extensionElements
            ext = build_extension_elements(se, definitions)

            # position (bounds from shape_index)
            bounds = None
            if shape_index:
                entry = shape_index.get(se_id)
                if entry:
                    bounds = entry.get("bounds")
            position = {"bounds": bounds}

            # lane_id
            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(se_id, shape_index, lanes)

            results.append({
                "id":      se_id,
                "name":    se_name,
                "type":    "startEvent",
                "subType": sub_type,
                "incoming": [],
                "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "position": position,
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           se_name,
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
    called_process_ids: Optional[set] = None
) -> dict:
    """
    Entry point wrapper untuk konsistensi dengan parser lain.

    Returns
    -------
    dict
        {"startEvent": [...]}
    """
    return {
        "startEvent": parse_start_events(
            root, definitions, lanes, shape_index, called_process_ids
        )
    }
