"""
helper.py  (new_xpdl)
=====================
Utility functions untuk XPDL parser:

- build_shape_index  : membangun {activity_id -> bounds} dari NodeGraphicsInfos
- build_edge_index   : membangun {transition_id -> waypoints} dari ConnectorGraphicsInfos
- is_inside_lane / find_lane_for_object / find_lane_for_connector  : tetap sama
- detect_source_tool : membaca <PackageHeader><Vendor>
- extract_metadata   : membaca <Package> + <PackageHeader> + <RedefinableHeader>
- build_overview     : identik dengan BPMN (logic counting generic)

Perbedaan utama dari BPMN helper:
  BPMN → posisi di <BPMNDiagram><BPMNShape><dc:Bounds x y width height>
  XPDL → posisi di <NodeGraphicsInfos><NodeGraphicsInfo Height Width>
                                       <Coordinates XCoordinate YCoordinate>
"""

import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

# ─── Namespace XPDL ──────────────────────────────────────────
_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


def _local(tag: str) -> str:
    """Return local name dari tag ElementTree (strip namespace URI)."""
    return tag.split("}")[-1] if "}" in tag else tag


# ─────────────────────────────────────────────────────────────
# HELPER: ambil NodeGraphicsInfo dari elemen XPDL
# ─────────────────────────────────────────────────────────────

def _get_node_graphics(elem: ET.Element) -> Optional[dict]:
    """
    Ambil bounds dari <NodeGraphicsInfos><NodeGraphicsInfo Height Width>
                                          <Coordinates XCoordinate YCoordinate>

    Returns dict {"x", "y", "width", "height"} atau None jika tidak ada.
    """
    ngi_list = elem.find(_xpdl("NodeGraphicsInfos"))
    if ngi_list is None:
        ngi_list = elem.find("NodeGraphicsInfos")
    if ngi_list is None:
        return None

    ngi = None
    for child in ngi_list:
        loc = _local(child.tag)
        if loc == "NodeGraphicsInfo":
            ngi = child
            break

    if ngi is None:
        return None

    width  = float(ngi.attrib.get("Width",  0))
    height = float(ngi.attrib.get("Height", 0))

    # Koordinat dari <Coordinates>
    coords = None
    for child in ngi:
        if _local(child.tag) == "Coordinates":
            coords = child
            break

    x = float(coords.attrib.get("XCoordinate", 0)) if coords is not None else 0.0
    y = float(coords.attrib.get("YCoordinate", 0)) if coords is not None else 0.0

    return {"x": x, "y": y, "width": width, "height": height}


# ─────────────────────────────────────────────────────────────
# SHAPE INDEX
# ─────────────────────────────────────────────────────────────

def build_shape_index(root: ET.Element) -> Dict[str, dict]:
    """
    Bangun index {element_id -> bounds} dari SELURUH elemen XPDL yang punya
    <NodeGraphicsInfos>.

    Elemen yang di-scan:
      - <Activity>       (semua flow objects)
      - <Pool>           (pool)
      - <Lane>           (lane)
      - <DataObject>     (artifacts)
      - <DataStoreReference>
      - <Artifact>       (annotation)

    Returns
    -------
    dict
        Key   = id elemen (str)
        Value = {"bounds": {"x", "y", "width", "height"}}
    """
    index: Dict[str, dict] = {}

    INDEXED_TAGS = {
        "activity", "pool", "lane",
        "dataobject", "datastorereference", "artifact",
        "workflowprocess"
    }

    for elem in root.iter():
        loc = _local(elem.tag).lower()
        if loc not in INDEXED_TAGS:
            continue

        elem_id = elem.attrib.get("Id") or elem.attrib.get("id")
        if not elem_id:
            continue

        bounds = _get_node_graphics(elem)
        if bounds is not None:
            index[elem_id] = {"bounds": bounds}

    return index


# ─────────────────────────────────────────────────────────────
# EDGE INDEX (Transition / Association waypoints)
# ─────────────────────────────────────────────────────────────

def build_edge_index(root: ET.Element) -> Dict[str, dict]:
    """
    Bangun index {transition_id -> waypoints} dari <Transition> dan <Association>.

    XPDL menyimpan waypoints di:
    <ConnectorGraphicsInfos>
      <ConnectorGraphicsInfo>
        <Coordinates XCoordinate="..." YCoordinate="..." />
        ...
      </ConnectorGraphicsInfo>
    </ConnectorGraphicsInfos>

    Returns
    -------
    dict
        Key   = id transisi/asosiasi (str)
        Value = {"waypoints": [{"x", "y"}, ...], "bounds": None}
    """
    index: Dict[str, dict] = {}

    EDGE_TAGS = {"transition", "association", "messageflow"}

    for elem in root.iter():
        loc = _local(elem.tag).lower()
        if loc not in EDGE_TAGS:
            continue

        elem_id = elem.attrib.get("Id") or elem.attrib.get("id")
        if not elem_id:
            continue

        waypoints: List[dict] = []

        # Cari <ConnectorGraphicsInfos>
        cgi_list = elem.find(_xpdl("ConnectorGraphicsInfos"))
        if cgi_list is None:
            cgi_list = elem.find("ConnectorGraphicsInfos")

        if cgi_list is not None:
            for cgi in cgi_list:
                if _local(cgi.tag) != "ConnectorGraphicsInfo":
                    continue
                for coord in cgi:
                    if _local(coord.tag) == "Coordinates":
                        waypoints.append({
                            "x": float(coord.attrib.get("XCoordinate", 0)),
                            "y": float(coord.attrib.get("YCoordinate", 0)),
                        })

        index[elem_id] = {
            "waypoints": waypoints,
            "bounds":    None,  # XPDL tidak menyimpan label bounds untuk connector
        }

    return index


# ─────────────────────────────────────────────────────────────
# LANE DETECTION — untuk Shape (x, y, width, height)
# ─────────────────────────────────────────────────────────────

def is_inside_lane(object_position: dict, lane_position: dict) -> bool:
    """
    Cek apakah sebuah object XPDL berada di dalam bounds sebuah lane.

    Parameters
    ----------
    object_position : {"x", "y", "width", "height"}
    lane_position   : {"x", "y", "width", "height"}
    """
    ox, oy = object_position["x"], object_position["y"]
    ow, oh = object_position["width"], object_position["height"]
    lx, ly = lane_position["x"], lane_position["y"]
    lw, lh = lane_position["width"], lane_position["height"]

    return (
        ox >= lx and
        ox + ow <= lx + lw and
        oy >= ly and
        oy + oh <= ly + lh
    )


def find_lane_for_object(
    object_id: str,
    shape_index: Dict[str, dict],
    lanes: List[dict]
) -> Optional[str]:
    """
    Cari lane_id dari suatu elemen berdasarkan posisi (bounds).

    Parameters
    ----------
    object_id   : id elemen XPDL
    shape_index : hasil build_shape_index()
    lanes       : list lane dict dari parse_lanes()

    Returns
    -------
    str or None
    """
    obj_shape = shape_index.get(object_id)
    if obj_shape is None:
        return None

    obj_pos = obj_shape.get("bounds")
    if obj_pos is None:
        return None

    for lane in lanes:
        lane_pos = lane.get("position", {})
        lane_bounds = lane_pos.get("bounds") if isinstance(lane_pos, dict) else None
        if lane_bounds and is_inside_lane(obj_pos, lane_bounds):
            return lane["id"]

    return None


# ─────────────────────────────────────────────────────────────
# LANE DETECTION — untuk Connector (waypoints)
# ─────────────────────────────────────────────────────────────

def _point_inside_lane(x: float, y: float, lane_bounds: dict) -> bool:
    lx, ly = lane_bounds["x"], lane_bounds["y"]
    lw, lh = lane_bounds["width"], lane_bounds["height"]
    return lx <= x <= lx + lw and ly <= y <= ly + lh


def find_lane_for_connector(
    waypoints: List[dict],
    lanes: List[dict]
) -> Optional[str]:
    """
    Cari lane_id untuk connector (Transition) berdasarkan waypoints.
    """
    if not waypoints:
        return None

    for lane in lanes:
        lane_pos    = lane.get("position", {})
        lane_bounds = lane_pos.get("bounds") if isinstance(lane_pos, dict) else None
        if lane_bounds is None:
            continue

        inside_count = sum(
            1 for wp in waypoints
            if _point_inside_lane(wp["x"], wp["y"], lane_bounds)
        )

        if inside_count > len(waypoints) / 2:
            return lane["id"]

    return None


# ─────────────────────────────────────────────────────────────
# SOURCE TOOL DETECTION
# ─────────────────────────────────────────────────────────────

def detect_source_tool(root: ET.Element) -> str:
    """
    Deteksi tool dari <PackageHeader><Vendor>.
    Bizagi selalu menghasilkan: "Bizagi Process Modeler."
    """
    header = root.find(_xpdl("PackageHeader"))
    if header is None:
        header = root.find("PackageHeader")
    if header is not None:
        vendor = header.find(_xpdl("Vendor"))
        if vendor is None:
            vendor = header.find("Vendor")
        if vendor is not None and vendor.text:
            return vendor.text.strip()
    return "Bizagi"


# ─────────────────────────────────────────────────────────────
# METADATA EXTRACTION
# ─────────────────────────────────────────────────────────────

def extract_metadata(root: ET.Element, file_path: Optional[Path] = None) -> dict:
    """
    Ekstrak metadata dari file XPDL (Package level).

    Sumber:
    - id           : Package.Id
    - name         : nama file dari file_path
    - version      : RedefinableHeader/Version
    - author       : RedefinableHeader/Author
    - created      : PackageHeader/Created
    - modified     : filesystem st_mtime
    - sourceFormat : "xpdl"
    - sourceTool   : PackageHeader/Vendor
    - parserVersion: "2.0.0"
    """
    metadata: dict = {
        "id":            None,
        "name":          None,
        "version":       None,
        "author":        None,
        "created":       None,
        "modified":      None,
        "sourceFormat":  "xpdl",
        "sourceTool":    None,
        "parserVersion": "2.0.0",
    }

    # id dari Package.Id
    metadata["id"] = root.attrib.get("Id") or root.attrib.get("id") or None

    # sourceTool dari Vendor
    metadata["sourceTool"] = detect_source_tool(root) or None

    # PackageHeader
    header = root.find(_xpdl("PackageHeader"))
    if header is None:
        header = root.find("PackageHeader")
    if header is not None:
        # created (ISO timestamp dari Bizagi)
        created_el = header.find(_xpdl("Created"))
        if created_el is None:
            created_el = header.find("Created")
        if created_el is not None and created_el.text:
            metadata["created"] = created_el.text.strip()

    # RedefinableHeader
    redef = root.find(_xpdl("RedefinableHeader"))
    if redef is None:
        redef = root.find("RedefinableHeader")
    if redef is not None:
        author_el = redef.find(_xpdl("Author"))
        if author_el is None:
            author_el = redef.find("Author")
        if author_el is not None and author_el.text:
            metadata["author"] = author_el.text.strip()

        version_el = redef.find(_xpdl("Version"))
        if version_el is None:
            version_el = redef.find("Version")
        if version_el is not None and version_el.text:
            metadata["version"] = version_el.text.strip()

    if metadata["version"] is None:
        metadata["version"] = "unknown"

    # Filesystem metadata
    if file_path is not None:
        fp = Path(file_path)
        metadata["name"] = fp.name

        try:
            stat = os.stat(fp)
            birth = getattr(stat, "st_birthtime", None)
            if birth is not None:
                metadata["created"] = datetime.fromtimestamp(birth).isoformat()
            metadata["modified"] = datetime.fromtimestamp(stat.st_mtime).isoformat()
        except Exception:
            pass

    return metadata


# ─────────────────────────────────────────────────────────────
# OVERVIEW BUILDER (identik dengan new_bpmn)
# ─────────────────────────────────────────────────────────────

def build_overview(parsed_result: dict) -> dict:
    """
    Bangun ringkasan (overview) dari hasil parse XPDL.
    Logic identik dengan new_bpmn — sudah generic berdasarkan key nama.
    """
    fo = parsed_result.get("flowObjects") or {}
    subprocess_list = fo.get("subprocess", [])

    flow_objects_count = {
        "startEvent":        len(fo.get("startEvent",        fo.get("startevent",        []))),
        "endEvent":          len(fo.get("endEvent",          fo.get("endevent",          []))),
        "intermediateEvent": len(fo.get("intermediateEvent", fo.get("intermediateevent", []))),
        "gateway":           len(fo.get("gateway", [])),
        "task":              len(fo.get("task", [])),
        "subprocess":        len(subprocess_list),
    }

    con = parsed_result.get("connector") or parsed_result.get("Connector") or {}
    connector_count = {
        "messageFlows":  len(con.get("messageFlows", [])),
        "sequenceFlows": len(con.get("sequenceFlows", [])),
        "association":   len(con.get("association", [])),
    }

    art = parsed_result.get("artifacts") or parsed_result.get("Artifacts") or {}
    artifacts_count = {
        "dataObject":  len(art.get("dataObject",  art.get("dataobject",  []))),
        "dataStore":   len(art.get("dataStore",   art.get("datastore",   []))),
        "annotation":  len(art.get("annotation", [])),
    }

    sw = parsed_result.get("swimlanes") or parsed_result.get("Swimlanes") or {}
    if isinstance(sw, dict):
        swimlanes_count = {
            "pools": len(sw.get("pools", [])),
            "lanes": len(sw.get("lanes", [])),
        }
    else:
        swimlanes_count = {"pools": 0, "lanes": 0}

    nested_count = sum(1 for sp in subprocess_list if sp.get("subType") == "callActivity")

    return {
        "flowObjects": flow_objects_count,
        "connector":   connector_count,
        "artifacts":   artifacts_count,
        "swimlanes":   swimlanes_count,
        "nested":      nested_count,
    }
