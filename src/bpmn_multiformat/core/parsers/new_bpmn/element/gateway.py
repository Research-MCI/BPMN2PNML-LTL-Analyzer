"""
gateway.py
==========
Parser untuk semua varian Gateway BPMN.

Logika type & subType
---------------------
- type   : selalu "gateway" (tetap, sesuai plan)
- subType: tergantung pada tag dan atribut:

  Tag biasa (tidak perlu atribut tambahan):
    parallelGateway     → "parallelGateway"
    exclusiveGateway    → "exclusiveGateway"
    inclusiveGateway    → "inclusiveGateway"
    complexGateway      → "complexGateway"

  eventBasedGateway:
    instantiate="false" atau tidak ada → "eventBasedGateway"  (string)
    instantiate="true"                 → dict dengan detail:
        {
            "eventBasedGateway": {
                "instantiate": "true",
                "eventGatewayType": "Exclusive" | "Parallel"
            }
        }
    Contoh dari BPMN:
      - Event-Based         (instantiate=false, Exclusive) → string "eventBasedGateway"
      - Exclusive Event-Based (instantiate=true, Exclusive) → dict
      - Parallel Event-Based  (instantiate=true, Parallel)  → dict

PENTING (Bug 2 fix)
-------------------
Hanya mengambil gateway yang merupakan direct children dari <process>.
Gateway yang ada di dalam <subProcess> TIDAK diambil di sini —
mereka ditangani oleh subprocess._build_inline_hierarchy().
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Union

_NS_BPMN = "http://www.omg.org/spec/BPMN/20100524/MODEL"

# Semua tag gateway yang valid (lowercase untuk matching)
_GATEWAY_TAGS = {
    "parallelgateway",
    "exclusivegateway",
    "inclusivegateway",
    "complexgateway",
    "eventbasedgateway",
}

def _bpmn(tag: str) -> str:
    return "{%s}%s" % (_NS_BPMN, tag)

def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


# ─────────────────────────────────────────────────────────────
# HELPER: resolve subType untuk gateway
# ─────────────────────────────────────────────────────────────

def _resolve_subtype(element: ET.Element, local_tag: str):
    """
    Tentukan subType gateway.

    Rules:
      - Non-eventBased gateway  → string  (nama tag)
            "parallelGateway", "exclusiveGateway", "inclusiveGateway", "complexGateway"

      - eventBasedGateway       → dict    (selalu, termasuk instantiate=false)
            {"eventBasedGateway": {"instantiate": "false"|"true", "eventGatewayType": "Exclusive"|"Parallel"}}
    """
    if local_tag.lower() != "eventbasedgateway":
        # Gateway biasa: subType = string
        return local_tag

    # eventBasedGateway: SELALU dict dengan instantiate dan eventGatewayType
    instantiate  = element.attrib.get("instantiate", "false").lower()
    gateway_type = element.attrib.get("eventGatewayType", "Exclusive")

    return {
        "eventBasedGateway": {
            "instantiate": instantiate,
            "eventGatewayType": gateway_type
        }
    }


# ─────────────────────────────────────────────────────────────
# PARSE GATEWAYS
# ─────────────────────────────────────────────────────────────

def parse_gateways(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse <gateway> HANYA dari direct children setiap <process>.
    Element di dalam <subProcess> TIDAK diambil di sini.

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
        for el in process:  # hanya direct children — TIDAK rekursif ke subProcess
            local_tag = _local(el.tag)
            if local_tag.lower() not in _GATEWAY_TAGS:
                continue

            el_id   = el.attrib.get("id", "")
            el_name = el.attrib.get("name", "") or None

            if not el_id or el_id in seen_ids:
                continue
            seen_ids.add(el_id)

            # subType → string atau dict
            sub_type = _resolve_subtype(el, local_tag)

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
                "type":    "gateway",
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

def parse_gateways_all(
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
        {"gateway": [...]}
    """
    return {
        "gateway": parse_gateways(
            root, definitions, lanes, shape_index, called_process_ids
        )
    }
