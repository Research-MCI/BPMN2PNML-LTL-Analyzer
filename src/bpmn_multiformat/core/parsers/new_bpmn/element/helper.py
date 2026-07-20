import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

# ─────────────────────────────────────────────────────────────
# UTILITY: ambil local name dari tag {ns}localname
# ─────────────────────────────────────────────────────────────

def _local(tag: str) -> str:
    """Return local name dari tag ElementTree (strip namespace URI)."""
    return tag.split("}")[-1] if "}" in tag else tag


# ─────────────────────────────────────────────────────────────
# DIAGRAM SHAPE INDEX
# ─────────────────────────────────────────────────────────────

def build_shape_index(root: ET.Element) -> Dict[str, dict]:
    """
    Bangun index {bpmnElement_id -> position dict} dari seluruh BPMNShape di dokumen.

    Pendekatan namespace-agnostic (local name matching) agar robust untuk
    semua variasi BPMN (Bizagi, Camunda, dll).

    Parameters
    ----------
    root : ET.Element
        Root element <definitions> dari dokumen BPMN.

    Returns
    -------
    dict
        Key   = bpmnElement id (str)
        Value = {"bounds": {"x": float, "y": float, "width": float, "height": float}}
    """
    index: Dict[str, dict] = {}
    for el in root.iter():
        if _local(el.tag) != "BPMNShape":
            continue

        elem_id = el.attrib.get("bpmnElement")
        if not elem_id:
            continue

        # Cari direct child "Bounds" (bukan yang di dalam BPMNLabel)
        # CATATAN: ini mencocokkan nama tag XML <dc:Bounds> yang case-sensitive
        bounds = None
        for child in el:
            if _local(child.tag) == "Bounds":
                bounds = child
                break  # ambil Bounds pertama (level langsung BPMNShape)

        if bounds is not None:
            index[elem_id] = {
                "bounds": {
                    "x":      float(bounds.attrib.get("x", 0)),
                    "y":      float(bounds.attrib.get("y", 0)),
                    "width":  float(bounds.attrib.get("width", 0)),
                    "height": float(bounds.attrib.get("height", 0)),
                }
            }
    return index


# ─────────────────────────────────────────────────────────────
# DIAGRAM EDGE INDEX
# ─────────────────────────────────────────────────────────────

def build_edge_index(root: ET.Element) -> Dict[str, dict]:
    """
    Bangun index {bpmnElement_id -> edge_data} dari seluruh BPMNEdge di dokumen.

    Pendekatan namespace-agnostic (local name matching).

    Parameters
    ----------
    root : ET.Element
        Root element <definitions> dari dokumen BPMN.

    Returns
    -------
    dict
        Key   = bpmnElement id (str)
        Value = {
            "waypoints": [{"x": float, "y": float}, ...],
            "bounds": {"x": float, "y": float, "width": float, "height": float} | None
        }
        bounds diambil dari BPMNLabel > bounds (posisi label teks connector).
    """
    index: Dict[str, dict] = {}
    for el in root.iter():
        if _local(el.tag) != "BPMNEdge":
            continue

        elem_id = el.attrib.get("bpmnElement")
        if not elem_id:
            continue

        waypoints: List[dict] = []
        bounds = None

        for child in el:
            cl = _local(child.tag)
            if cl == "waypoint":
                waypoints.append({
                    "x": float(child.attrib.get("x", 0)),
                    "y": float(child.attrib.get("y", 0)),
                })
            elif cl == "BPMNLabel":
                # Cari Bounds di dalam BPMNLabel (tag XML: <dc:Bounds>)
                for label_child in child:
                    if _local(label_child.tag) == "Bounds":
                        bounds = {
                            "x":      float(label_child.attrib.get("x", 0)),
                            "y":      float(label_child.attrib.get("y", 0)),
                            "width":  float(label_child.attrib.get("width", 0)),
                            "height": float(label_child.attrib.get("height", 0)),
                        }
                        break

        index[elem_id] = {
            "waypoints": waypoints,
            "bounds":    bounds,
        }
    return index


# ─────────────────────────────────────────────────────────────
# LANE DETECTION — untuk Shape (x, y, width, height)
# ─────────────────────────────────────────────────────────────

def is_inside_lane(object_position: dict, lane_position: dict) -> bool:
    """
    Cek apakah sebuah object BPMN berada sepenuhnya di dalam bounds sebuah lane.
    Dipakai untuk element yang memiliki width dan height (task, event, gateway, dll).

    Parameters
    ----------
    object_position : dict  — {"x", "y", "width", "height"} object
    lane_position   : dict  — {"x", "y", "width", "height"} lane

    Returns
    -------
    bool — True jika object sepenuhnya di dalam lane.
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
    Cari lane_id dari sebuah object BPMN berdasarkan posisi BPMNShape (bounds).
    Dipakai untuk Task, Event, Gateway, dll yang punya width & height.

    Parameters
    ----------
    object_id   : id elemen BPMN
    shape_index : hasil build_shape_index()
    lanes       : list lane dict (dari parse_lanes), harus punya key 'id' dan 'position'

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
# LANE DETECTION — untuk Connector (waypoints: x, y saja)
# ─────────────────────────────────────────────────────────────

def _point_inside_lane(x: float, y: float, lane_bounds: dict) -> bool:
    """
    Cek apakah titik (x, y) berada dalam bounds sebuah lane.
    Lane check menggunakan >= dan <= (inklusif) karena connector sering tepat di tepi.

    Parameters
    ----------
    x, y        : koordinat titik yang diperiksa
    lane_bounds : {"x", "y", "width", "height"} dari lane
    """
    lx, ly = lane_bounds["x"], lane_bounds["y"]
    lw, lh = lane_bounds["width"], lane_bounds["height"]
    return lx <= x <= lx + lw and ly <= y <= ly + lh


def find_lane_for_connector(
    waypoints: List[dict],
    lanes: List[dict]
) -> Optional[str]:
    """
    Cari lane_id untuk connector (sequenceFlow / association) berdasarkan waypoints.

    Strategi: cek setiap waypoint secara berurutan, mulai dari yang pertama
    (sisi source element). Lane pertama yang mengandung waypoint = lane connector.
    Jika tidak ada yang cocok, kembalikan None (connector cross-lane / cross-pool).

    Parameters
    ----------
    waypoints : list of {"x": float, "y": float}  — dari build_edge_index
    lanes     : list lane dict (dari parse_lanes), harus punya 'id' dan 'position'

    Returns
    -------
    str or None — lane_id jika ditemukan, None jika cross-lane atau cross-pool.

    Notes
    -----
    - Connector cross-lane yang sumber dan tujuannya di lane berbeda → None (benar)
    - Connector dalam 1 lane yang sama → lane_id terisi dari waypoint pertama
    - messageFlow selalu cross-pool → None (dipanggil dari parse_message_flows yang
      memang sudah hardcode None, tidak perlu menggunakan fungsi ini)
    """
    if not waypoints:
        return None

    for lane in lanes:
        lane_pos    = lane.get("position", {})
        lane_bounds = lane_pos.get("bounds") if isinstance(lane_pos, dict) else None
        if lane_bounds is None:
            continue

        # Hitung berapa waypoints yang ada di dalam lane ini
        inside_count = sum(
            1 for wp in waypoints
            if _point_inside_lane(wp["x"], wp["y"], lane_bounds)
        )

        # Connector dianggap berada di lane ini jika MAYORITAS waypoints-nya ada di sana
        if inside_count > len(waypoints) / 2:
            return lane["id"]

    return None


# ─────────────────────────────────────────────────────────────
# SOURCE TOOL DETECTION
# ─────────────────────────────────────────────────────────────

# Pemetaan targetNamespace ke nama tool
_NAMESPACE_TOOL_MAP = {
    "http://www.bizagi.com": "Bizagi",
    "http://bonitasoft.com": "Bonita",
    "http://bpmn.io/schema/bpmn": "bpmn.io",   # default bpmn.io — bisa dioverride oleh exporter
}

# Pemetaan exporter attribute ke nama tool (cek substring, case-insensitive)
_EXPORTER_TOOL_MAP = [
    ("camunda", "Camunda Modeler"),
    ("bpmn-js", "bpmn.io"),
    ("bonitasoft", "Bonita"),
    ("bizagi", "Bizagi"),
]


def detect_source_tool(root: ET.Element) -> str:
    """
    Deteksi tool yang dipakai untuk membuat file BPMN.

    Prioritas deteksi:
    1. ``exporter`` attribute pada <definitions> — paling spesifik.
       Camunda menggunakan ``targetNamespace=http://bpmn.io/schema/bpmn`` (sama dengan
       bpmn.io murni), sehingga eksporter harus dicek LEBIH DULU.
    2. ``targetNamespace`` attribute pada <definitions> — sebagai fallback.

    Parameters
    ----------
    root : ET.Element
        Root element <definitions> dari dokumen BPMN.

    Returns
    -------
    str
        Nama tool (misal "Camunda Modeler", "bpmn.io", "Bonita", "Bizagi"),
        atau string kosong jika tidak terdeteksi.
    """
    exporter = root.attrib.get("exporter", "").strip()
    if exporter:
        exporter_lower = exporter.lower()
        for keyword, tool_name in _EXPORTER_TOOL_MAP:
            if keyword in exporter_lower:
                # Untuk Camunda: kembalikan nilai asli exporter agar lebih informatif
                if keyword == "camunda":
                    return exporter  # e.g. "Camunda Modeler"
                return tool_name
        # Exporter ada tapi tidak dikenali → kembalikan nilai aslinya
        return exporter

    # Fallback: deteksi dari targetNamespace
    namespace = root.attrib.get("targetNamespace", "")
    for ns_prefix, tool_name in _NAMESPACE_TOOL_MAP.items():
        if namespace.startswith(ns_prefix):
            return tool_name

    return ""


# ─────────────────────────────────────────────────────────────
# METADATA EXTRACTION
# ─────────────────────────────────────────────────────────────

def extract_metadata(root: ET.Element, file_path: Optional[Path] = None) -> dict:
    """
    Ekstrak metadata dari file BPMN v2.

    Sumber data metadata:
    - id            : attribute ``id`` pada <definitions>
    - name          : nama file (stem) dari file_path
    - version       : attribute ``exporterVersion`` pada <definitions>;
                      jika tidak ada, fallback ke XML declaration version
    - author        : attribute ``ModifiedBy`` pada elemen Bizagi (jika ada)
    - created       : st_birthtime / st_ctime dari filesystem (best-effort)
    - modified      : st_mtime dari filesystem
    - sourceFormat : konstanta "bpmn"
    - sourceTool   : dideteksi via detect_source_tool()
    - parserVersion: konstanta "2.0.0"

    Catatan filesystem:
    - ``name`` dan ``modified`` selalu reliable di semua OS.
    - ``created`` menggunakan st_birthtime jika tersedia (Python 3.12+ / macOS / Windows),
      fallback ke st_ctime. Di Linux st_ctime adalah *inode change time*, bukan creation
      time, sehingga nilainya hanya approximate.
    - ``author`` TIDAK diambil dari OS owner karena tidak portable di lingkungan server.
      Hanya diambil dari atribut XML Bizagi ``ModifiedBy``.

    Parameters
    ----------
    root : ET.Element
        Root element <definitions> dari dokumen BPMN.
    file_path : Path or None
        Path absolut atau relatif ke file BPMN. Jika None, field
        filesystem (name, created, modified) akan bernilai None / "".

    Returns
    -------
    dict
        {
            "id": str | None,
            "name": str | None,
            "version": str | None,
            "author": str,
            "created": str,    # ISO-8601 atau ""
            "modified": str,   # ISO-8601 atau ""
            "sourceFormat": "bpmn",
            "sourceTool": str,
            "parserVersion": "2.0.0"
        }
    """
    metadata: dict = {
        "id":             None,
        "name":           None,
        "version":        None,
        "author":         None,
        "created":        None,
        "modified":       None,
        "sourceFormat":  "bpmn",
        "sourceTool":    None,
        "parserVersion": "2.0.0",
    }

    # ── 1. ID dari <definitions> ──────────────────────────────
    metadata["id"] = root.attrib.get("id") or None

    # ── 2. exporterVersion → version ─────────────────────────
    exporter_ver = root.attrib.get("exporterVersion", "").strip()
    if exporter_ver:
        metadata["version"] = exporter_ver
    else:
        # Fallback: baca deklarasi <?xml version="..."?> dari file
        if file_path is not None:
            try:
                with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                    for _ in range(3):   # cek 3 baris pertama saja
                        line = f.readline()
                        m = re.search(r'<\?xml\s+version="([^"]+)"', line)
                        if m:
                            metadata["version"] = m.group(1)
                            break
            except Exception:
                pass
        if metadata["version"] is None:
            metadata["version"] = "unknown"

    # ── 3. sourceTool ───────────────────────────────────────
    metadata["sourceTool"] = detect_source_tool(root) or None

    # ── 4. author — hanya dari Bizagi ModifiedBy ─────────────
    for elem in root.iter():
        if "ModifiedBy" in elem.attrib:
            metadata["author"] = elem.attrib["ModifiedBy"]
            break

    # ── 5. Metadata filesystem ───────────────────────────────
    if file_path is not None:
        fp = Path(file_path)
        metadata["name"] = fp.name   # nama lengkap, misal "diagram.bpmn"

        try:
            stat = os.stat(fp)

            # created: gunakan st_birthtime jika ada (Windows / macOS),
            # fallback ke st_ctime (Linux ≈ inode change time, bukan birth time)
            birth = getattr(stat, "st_birthtime", None)
            ts_created = birth if birth is not None else stat.st_ctime
            metadata["created"] = datetime.fromtimestamp(ts_created).isoformat()

            # modified: st_mtime — reliable di semua OS
            metadata["modified"] = datetime.fromtimestamp(stat.st_mtime).isoformat()

        except Exception:
            pass  # biarkan created / modified tetap ""

    return metadata


# ─────────────────────────────────────────────────────────────
# OVERVIEW BUILDER
# ─────────────────────────────────────────────────────────────

def build_overview(parsed_result: dict) -> dict:
    """
    Bangun ringkasan (overview) dari hasil parse BPMN.

    Menghitung jumlah elemen pada setiap kategori:
    - flowObjects  : startEvent, endEvent, intermediateEvent, gateway, task, subprocess
    - connector    : messageFlows, sequenceFlows, association
    - artifacts    : dataObject, dataStore, annotation
    - swimlanes    : pools, lanes
    - nested       : jumlah subprocess yang memiliki hierarchy terisi (bukan None)

    Fungsi ini bekerja baik untuk output top-level (dari parser.py) maupun
    untuk dict hierarchy di dalam setiap subprocess, sehingga setiap level
    memiliki overview-nya sendiri.

    Parameters
    ----------
    parsed_result : dict
        Dict hasil parse yang memiliki struktur:
        {
            "flowObjects": {
                "startEvent": [...],
                "endEvent": [...],
                "intermediateEvent": [...],
                "gateway": [...],
                "task": [...],
                "subprocess": [...]
            },
            "connector": {          # atau "Connector" (hierarchy subprocess)
                "messageFlows": [...],
                "sequenceFlows": [...],
                "association": [...]
            },
            "artifacts": {          # atau "Artifacts" (hierarchy subprocess)
                "dataobject"/"dataObject": [...],
                "datastore"/"dataStore": [...],
                "annotation": [...]
            },
            "swimlanes": {          # atau "Swimlanes" (hierarcy subprocess)
                "pools": [...],
                "lanes": [...]
            }
        }

    Returns
    -------
    dict
        {
            "flowObjects": {
                "startEvent": int,
                "endEvent": int,
                "intermediateEvent": int,
                "gateway": int,
                "task": int,
                "subprocess": int
            },
            "connector": {
                "messageFlows": int,
                "sequenceFlows": int,
                "association": int
            },
            "artifacts": {
                "dataObject": int,
                "dataStore": int,
                "annotation": int
            },
            "swimlanes": {
                "pools": int,
                "lanes": int
            },
            "nested": int
        }
    """
    # ── flowObjects ──────────────────────────────────────────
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

    # ── connector ────────────────────────────────────────────
    # Key bisa "connector" (top-level) atau "Connector" (hierarchy subprocess)
    con = parsed_result.get("connector") or parsed_result.get("Connector") or {}
    connector_count = {
        "messageFlows":  len(con.get("messageFlows", [])),
        "sequenceFlows": len(con.get("sequenceFlows", [])),
        "association":   len(con.get("association", [])),
    }

    # ── artifacts ────────────────────────────────────────────
    # Key bisa "artifacts" (top-level) atau "Artifacts" (hierarchy subprocess)
    art = parsed_result.get("artifacts") or parsed_result.get("Artifacts") or {}
    artifacts_count = {
        "dataObject":  len(art.get("dataObject",  art.get("dataobject",  []))),
        "dataStore":   len(art.get("dataStore",   art.get("datastore",   []))),
        "annotation":  len(art.get("annotation", [])),
    }

    # ── swimlanes ────────────────────────────────────────────
    # Key bisa "swimlanes" (top-level) atau "Swimlanes" (hierarchy subprocess)
    sw = parsed_result.get("swimlanes") or parsed_result.get("Swimlanes") or {}
    if isinstance(sw, dict):
        swimlanes_count = {
            "pools": len(sw.get("pools", [])),
            "lanes": len(sw.get("lanes", [])),
        }
    else:
        # Swimlanes = None pada hierarchy subprocess
        swimlanes_count = {"pools": 0, "lanes": 0}

    # ── nested ───────────────────────────────────────────────
    # Hitung subprocess bertipe callActivity (= subprocess yang memiliki nested process)
    nested_count = sum(1 for sp in subprocess_list if sp.get("subType") == "callActivity")

    return {
        "flowObjects": flow_objects_count,
        "connector":   connector_count,
        "artifacts":   artifacts_count,
        "swimlanes":   swimlanes_count,
        "nested":      nested_count,
    }
