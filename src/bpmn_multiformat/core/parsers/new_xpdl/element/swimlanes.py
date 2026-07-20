"""
swimlanes.py  (new_xpdl)
========================
Parser untuk Pool dan Lane di XPDL (Bizagi).

Perbedaan dari BPMN:
  BPMN → Pool dari <collaboration><participant processRef="...">
          Lane dari <process><laneSet><lane>

  XPDL → Pool dari <Pools><Pool Id Name Process BoundaryVisible>
          Lane dari <Pool><Lanes><Lane Id Name ParentPool>
          Posisi dari <NodeGraphicsInfos><NodeGraphicsInfo Height Width>
                                          <Coordinates XCoordinate YCoordinate>

"Process" attribute pada <Pool> adalah setara dengan processRef di BPMN.
"ParentPool" pada <Lane> menunjuk ke Pool.Id-nya.
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


from .helper import build_shape_index, is_inside_lane, find_lane_for_object
_build_shape_index = build_shape_index  # alias backward-compat


# ─────────────────────────────────────────────────────────────
# BAGIAN 1 – PARSE POOLS
# ─────────────────────────────────────────────────────────────

def parse_pools(
    root: ET.Element,
    definitions: Dict[str, dict],
    shape_index: Optional[Dict[str, dict]] = None
) -> List[dict]:
    """
    Parse seluruh <Pool> dari <Pools> di level Package.

    Schema output setiap pool:
    {
        "id": str,
        "name": str | None,
        "processRef": str | None,   ← dari Pool.Process
        "documentation": None,      ← XPDL tidak punya documentation di Pool
        "extensionElements": {...},
        "position": {"bounds": {"x", "y", "width", "height"}}
    }
    """
    from .extendedAttribute import build_extension_elements

    if shape_index is None:
        shape_index = build_shape_index(root)

    pools: List[dict] = []

    pools_elem = root.find(_xpdl("Pools"))
    if pools_elem is None:
        pools_elem = root.find("Pools")
    if pools_elem is None:
        return pools

    for pool in pools_elem:
        if _local(pool.tag) != "Pool":
            continue

        p_id          = pool.attrib.get("Id", "") or pool.attrib.get("id", "")
        p_name        = pool.attrib.get("Name", "") or None
        p_process_ref = pool.attrib.get("Process", "") or None

        ext = build_extension_elements(pool, definitions)

        pos = shape_index.get(p_id, {})
        b   = pos.get("bounds", {})

        pools.append({
            "id":            p_id,
            "name":          p_name,
            "processRef":    p_process_ref,
            "documentation": None,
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
    Parse seluruh <Lane> dari <Pool><Lanes> di level Package.

    Schema output setiap lane:
    {
        "id": str,
        "name": str | None,
        "pool_processRef": str | None,  ← process id dari Pool yang mengandung lane ini
        "documentation": None,
        "extensionElements": {...},
        "position": {"bounds": {"x", "y", "width", "height"}}
    }

    Notes
    -----
    - Lane.ParentPool menunjuk ke Pool.Id, bukan Pool.Process.
      Kita perlu me-resolve Pool.Id → Pool.Process untuk mengisi pool_processRef.
    - Posisi Lane bersifat relatif terhadap pool di Bizagi, namun untuk
      konsistensi dengan BPMN output kita gunakan nilai apa adanya dari NodeGraphicsInfo.
    """
    from .extendedAttribute import build_extension_elements

    if shape_index is None:
        shape_index = build_shape_index(root)

    # Build mapping Pool.Id → Pool.Process
    pool_id_to_process: Dict[str, str] = {}
    pools_elem = root.find(_xpdl("Pools"))
    if pools_elem is None:
        pools_elem = root.find("Pools")
    if pools_elem is not None:
        for pool in pools_elem:
            if _local(pool.tag) != "Pool":
                continue
            p_id      = pool.attrib.get("Id", "") or pool.attrib.get("id", "")
            p_process = pool.attrib.get("Process", "") or ""
            if p_id:
                pool_id_to_process[p_id] = p_process

    lanes: List[dict] = []

    if pools_elem is None:
        return lanes

    for pool in pools_elem:
        if _local(pool.tag) != "Pool":
            continue

        p_id      = pool.attrib.get("Id", "") or pool.attrib.get("id", "")
        p_process = pool_id_to_process.get(p_id, "")

        lanes_elem = pool.find(_xpdl("Lanes"))
        if lanes_elem is None:
            lanes_elem = pool.find("Lanes")
        if lanes_elem is None:
            continue

        for lane in lanes_elem:
            if _local(lane.tag) != "Lane":
                continue

            lane_id   = lane.attrib.get("Id", "") or lane.attrib.get("id", "")
            lane_name = lane.attrib.get("Name", "") or None

            ext = build_extension_elements(lane, definitions)

            pos = shape_index.get(lane_id, {})
            b   = pos.get("bounds", {})

            lanes.append({
                "id":              lane_id,
                "name":            lane_name,
                "pool_processRef": p_process or None,
                "documentation":   None,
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
# BAGIAN 3 – ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_swimlanes(
    root: ET.Element,
    definitions: Dict[str, dict]
) -> dict:
    """
    Entry point untuk parsing keseluruhan bagian Swimlanes XPDL.

    Returns
    -------
    dict
        {"pools": [...], "lanes": [...]}
    """
    shape_index = build_shape_index(root)
    return {
        "pools": parse_pools(root, definitions, shape_index),
        "lanes": parse_lanes(root, definitions, shape_index),
    }


def parse_lanes_only(
    root: ET.Element,
    definitions: Dict[str, dict],
    shape_index: Optional[Dict[str, dict]] = None
) -> List[dict]:
    """Helper: parse lanes saja (dipakai oleh parser.py)."""
    if shape_index is None:
        shape_index = build_shape_index(root)
    return parse_lanes(root, definitions, shape_index)