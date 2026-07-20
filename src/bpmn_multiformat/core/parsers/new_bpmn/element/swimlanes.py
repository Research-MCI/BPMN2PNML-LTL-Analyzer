import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

# ─── Namespace ───────────────────────────────────────────────
_NS_BPMN = "http://www.omg.org/spec/BPMN/20100524/MODEL"

def _bpmn(tag: str) -> str:
    return "{%s}%s" % (_NS_BPMN, tag)


# ─── Import helpers dari modul helper ────────────────────────
from .helper import build_shape_index, is_inside_lane, find_lane_for_object

# Alias agar backward-compatible dengan kode test lama yang pakai _build_shape_index
_build_shape_index = build_shape_index


# ─────────────────────────────────────────────────────────────
# BAGIAN 1 – PARSE POOLS (participant)
# ─────────────────────────────────────────────────────────────

def parse_pools(
    root: ET.Element,
    definitions: Dict[str, dict],
    shape_index: Optional[Dict[str, dict]] = None
) -> List[dict]:
    """
    Parse seluruh <participant> dari collaboration menjadi list pool dict.

    Schema output setiap pool:
    {
        "id": str,
        "name": str,
        "processRef": str,
        "documentation": str,
        "extensionElements": {
            "extendedAttributeDefinition": [...],
            "extendedAttributeValues": [...]
        },
        "position": {"x": float, "y": float, "width": float, "height": float}
    }

    Parameters
    ----------
    root        : root elemen XML <definitions>
    definitions : hasil parse_extended_attribute_definitions dari collaboration
    shape_index : hasil build_shape_index(root), dipakai untuk ambil posisi.
                  Jika None, akan dibangun otomatis.
    """
    from .extendedAttribute import build_extension_elements

    if shape_index is None:
        shape_index = build_shape_index(root)

    pools: List[dict] = []

    collab = root.find(_bpmn("collaboration"))
    if collab is None:
        return pools

    for participant in collab.findall(_bpmn("participant")):
        p_id          = participant.attrib.get("id", "")
        p_name        = participant.attrib.get("name", "") or None
        p_process_ref = participant.attrib.get("processRef", "") or None

        # documentation
        doc_elem = participant.find(_bpmn("documentation"))
        documentation = None
        if doc_elem is not None and doc_elem.text:
            documentation = doc_elem.text.strip()

        # extensionElements (extended attributes)
        ext = build_extension_elements(participant, definitions)

        # position dari BPMNShape
        pos = shape_index.get(p_id, {})
        b   = pos.get("bounds", {})

        pools.append({
            "id":            p_id,
            "name":          p_name,
            "processRef":    p_process_ref,
            "documentation": documentation,
            "extensionElements": ext,
            "position": {
                "bounds": {
                    "x":      b.get("x", 0),
                    "y":      b.get("y", 0),
                    "width":  b.get("width", 0),
                    "height": b.get("height", 0),
                }
            }
        })

    return pools


# ─────────────────────────────────────────────────────────────
# BAGIAN 2 – PARSE LANES
# ─────────────────────────────────────────────────────────────

def parse_lanes(
    root: ET.Element,
    definitions: Dict[str, dict],
    shape_index: Optional[Dict[str, dict]] = None
) -> List[dict]:
    """
    Parse seluruh <lane> dari semua <process> menjadi list lane dict.

    Schema output setiap lane:
    {
        "id": str,
        "name": str,
        "pool_processRef": str,   <- = process.attrib['id'] = processRef pada participant
        "documentation": str,
        "extensionElements": {
            "extendedAttributeDefinition": [...],
            "extendedAttributeValues": [...]
        },
        "position": {"x": float, "y": float, "width": float, "height": float}
    }

    Parameters
    ----------
    root        : root elemen XML <definitions>
    definitions : hasil parse_extended_attribute_definitions dari collaboration
    shape_index : hasil build_shape_index(root), dipakai untuk ambil posisi.
                  Jika None, akan dibangun otomatis.

    Notes
    -----
    - `pool_processRef` = process.attrib['id'] karena process.id == participant.processRef.
      Ini kunci untuk menghubungkan lane ke pool-nya.
    - Lane dapat memiliki extended attribute di Bizagi (tipe Lane).
    """
    from .extendedAttribute import build_extension_elements

    if shape_index is None:
        shape_index = build_shape_index(root)

    lanes: List[dict] = []

    for process in root.findall(_bpmn("process")):
        process_id = process.attrib.get("id", "")

        for lane_set in process.findall(_bpmn("laneSet")):
            for lane in lane_set.findall(_bpmn("lane")):
                lane_id   = lane.attrib.get("id", "")
                lane_name = lane.attrib.get("name", "") or None

                # documentation
                doc_elem = lane.find(_bpmn("documentation"))
                documentation = None
                if doc_elem is not None and doc_elem.text:
                    documentation = doc_elem.text.strip()

                # extensionElements
                ext = build_extension_elements(lane, definitions)

                # position dari BPMNShape
                pos = shape_index.get(lane_id, {})
                b   = pos.get("bounds", {})

                lanes.append({
                    "id":              lane_id,
                    "name":            lane_name,
                    "pool_processRef": process_id,
                    "documentation":   documentation,
                    "extensionElements": ext,
                    "position": {
                        "bounds": {
                            "x":      b.get("x", 0),
                            "y":      b.get("y", 0),
                            "width":  b.get("width", 0),
                            "height": b.get("height", 0),
                        }
                    }
                })

    return lanes


# ─────────────────────────────────────────────────────────────
# BAGIAN 3 – ENTRY POINT utama
# ─────────────────────────────────────────────────────────────

def parse_swimlanes(
    root: ET.Element,
    definitions: Dict[str, dict]
) -> dict:
    """
    Entry point untuk parsing keseluruhan bagian Swimlanes.

    Parameters
    ----------
    root        : root elemen XML <definitions>
    definitions : hasil parse_extended_attribute_definitions dari collaboration

    Returns
    -------
    dict
        {
            "pools": [...],   <- hasil parse_pools
            "lanes": [...]    <- hasil parse_lanes
        }
    """
    shape_index = build_shape_index(root)

    return {
        "pools": parse_pools(root, definitions, shape_index),
        "lanes": parse_lanes(root, definitions, shape_index),
    }