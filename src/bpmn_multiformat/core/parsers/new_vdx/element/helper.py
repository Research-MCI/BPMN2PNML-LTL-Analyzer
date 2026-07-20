import re
import os
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# ─────────────────────────────────────────────────────────────
# KONSTANTA
# ─────────────────────────────────────────────────────────────

NS    = "{http://schemas.microsoft.com/visio/2003/core}"
SCALE = 96.0   # 1 inci = 96 piksel (DPI standar)


# ─────────────────────────────────────────────────────────────
# NAMESPACE HELPERS
# ─────────────────────────────────────────────────────────────

def child(el, tag):
    return el.find(NS + tag)

def children(el, tag):
    return el.findall(NS + tag)

def lname(tag: str) -> str:
    return tag.split("}")[1] if "}" in tag else tag


# ─────────────────────────────────────────────────────────────
# TEXT EXTRACTION
# ─────────────────────────────────────────────────────────────

def get_text(shape) -> Optional[str]:
    t = child(shape, "Text")
    if t is None:
        return None
    return "".join(t.itertext()).strip() or None


# ─────────────────────────────────────────────────────────────
# SHAPE DATA (Prop)
# ─────────────────────────────────────────────────────────────

def get_prop(shape, name: str) -> Optional[str]:
    for p in children(shape, "Prop"):
        if p.get("Name") == name:
            v = child(p, "Value")
            return v.text if v is not None else None
    return None


# ─────────────────────────────────────────────────────────────
# GEOMETRY
# ─────────────────────────────────────────────────────────────

def get_xform(shape) -> Optional[dict]:
    xf = child(shape, "XForm")
    if xf is None:
        return None
    def f(k):
        el = child(xf, k)
        return float(el.text) if el is not None and el.text else 0.0
    return {
        "PinX":    f("PinX"),
        "PinY":    f("PinY"),
        "Width":   f("Width"),
        "Height":  f("Height"),
        "LocPinX": f("LocPinX"),
        "LocPinY": f("LocPinY"),
    }


def to_bounds(xf, page_height: float, scale: float = SCALE) -> dict:
    """Konversi XForm Visio ke bounds top-left piksel. Selalu kembalikan float."""
    if xf is None:
        return {"x": 0.0, "y": 0.0, "width": 0.0, "height": 0.0}
    left   = xf["PinX"] - xf["LocPinX"]
    bottom = xf["PinY"] - xf["LocPinY"]
    return {
        "x":      float(left  * scale),
        "y":      float((page_height - (bottom + xf["Height"])) * scale),
        "width":  float(xf["Width"]  * scale),
        "height": float(xf["Height"] * scale),
    }


# ─────────────────────────────────────────────────────────────
# ID GENERATION
# ─────────────────────────────────────────────────────────────

def slugify(s: str) -> str:
    """'Start Event.21' -> 'Start_Event_21'"""
    return re.sub(r"[^A-Za-z0-9]", "_", s).strip("_")


def gen_id(shape, prefix: str = "Id") -> str:
    nameu = shape.get("NameU") or ("Shape_" + shape.get("ID", "0"))
    return f"{prefix}_{slugify(nameu)}"


# ─────────────────────────────────────────────────────────────
# MASTER NAME NORMALIZATION & CLASSIFICATION
# ─────────────────────────────────────────────────────────────

def normalize_master(name: str) -> str:
    """'Multi-Instance Loop Task Manual.124' -> 'multi-instance loop task manual'"""
    name = re.sub(r"\.\d+$", "", name or "")
    return re.sub(r"\s+", " ", name).strip().lower()


def classify(master_name: str) -> str:
    m = normalize_master(master_name)
    if not m:
        return "unknown"
    # Connector harus dicek lebih dulu — "sequence flow" mengandung kata lain
    if "sequence flow" in m or "message flow" in m or "association" in m:
        return "connector"
    if "cff container" in m:
        return "pool"
    if m == "pool / lane":
        return "lane"
    if "data object" in m:
        return "artifact_dataobject"
    if "data store" in m:
        return "artifact_datastore"
    if "text annotation" in m:
        return "artifact_annotation"
    # Sub-process sebelum gateway/task agar "sub-process" tidak salah terklasifikasi
    if "sub-process" in m:
        return "subprocess"
    if "gateway" in m:
        return "gateway"
    if m.startswith("start"):
        return "startEvent"
    if m.startswith("end"):
        return "endEvent"
    if m.startswith("intermediate"):
        return "intermediateEvent"
    if "task" in m:
        return "task"
    return "unknown"


# ─────────────────────────────────────────────────────────────
# PAGE HEIGHT
# ─────────────────────────────────────────────────────────────

def read_page_height(page) -> float:
    page_sheet = child(page, "PageSheet")
    if page_sheet is None:
        return 11.0   # default Letter
    # PageHeight ada di dalam PageSheet > PageProps > PageHeight
    page_props = child(page_sheet, "PageProps")
    if page_props is not None:
        ph = child(page_props, "PageHeight")
        if ph is not None and ph.text:
            return float(ph.text)
    # Fallback: coba langsung di PageSheet
    ph = child(page_sheet, "PageHeight")
    return float(ph.text) if ph is not None and ph.text else 11.0


# ─────────────────────────────────────────────────────────────
# CONNECTIVITY INDEX
# ─────────────────────────────────────────────────────────────

def index_connects(connects_el) -> Dict[str, dict]:
    """
    Bangun {connector_id -> {"source": shape_id, "target": shape_id}}.
    FromCell="BeginX" -> source, "EndX" -> target.
    """
    endpoints: Dict[str, dict] = {}
    if connects_el is None:
        return endpoints
    for conn in children(connects_el, "Connect"):
        from_sheet = conn.get("FromSheet")   # ID connector
        from_cell  = conn.get("FromCell")    # "BeginX" atau "EndX"
        to_sheet   = conn.get("ToSheet")     # ID shape tujuan
        if from_sheet not in endpoints:
            endpoints[from_sheet] = {"source": "", "target": ""}
        if from_cell == "BeginX":
            endpoints[from_sheet]["source"] = to_sheet
        elif from_cell == "EndX":
            endpoints[from_sheet]["target"] = to_sheet
    return endpoints


def build_io_maps(
    endpoints: Dict[str, dict],
) -> Tuple[Dict[str, List[str]], Dict[str, List[str]]]:
    """
    Kembalikan (incoming_map, outgoing_map).
    incoming[node_id]  = [connector_id, ...]  — konektor masuk ke node
    outgoing[node_id]  = [connector_id, ...]  — konektor keluar dari node
    """
    incoming: Dict[str, List[str]] = {}
    outgoing: Dict[str, List[str]] = {}
    for cid, ep in endpoints.items():
        src = ep.get("source", "")
        tgt = ep.get("target", "")
        if src:
            outgoing.setdefault(src, []).append(cid)
        if tgt:
            incoming.setdefault(tgt, []).append(cid)
    return incoming, outgoing


# ─────────────────────────────────────────────────────────────
# CONNECTOR GEOMETRY HELPERS
# ─────────────────────────────────────────────────────────────

def local_to_page(geom_row, xf1d, page_height: float, scale: float = SCALE) -> dict:
    """
    Konversi satu row Geom (MoveTo/LineTo) ke koordinat page top-left piksel.
    BeginX/Y di XForm1D = titik awal konektor dalam page coord (Visio kiri-bawah).
    """
    def _get_xf1d(tag):
        el = child(xf1d, tag)
        return float(el.text) if el is not None and el.text else 0.0
    def _get_row(tag):
        el = child(geom_row, tag)
        return float(el.text) if el is not None and el.text else 0.0

    bx = _get_xf1d("BeginX")
    by = _get_xf1d("BeginY")
    rx = _get_row("X")
    ry = _get_row("Y")
    px, py = bx + rx, by + ry
    return {"x": px * scale, "y": (page_height - py) * scale}


def connector_bounds(shape, page_height: float, scale: float = SCALE) -> dict:
    """Bounding box konektor dari BeginX/Y dan EndX/Y (float piksel)."""
    xf1d = child(shape, "XForm1D")
    if xf1d is None:
        return {"x": 0.0, "y": 0.0, "width": 0.0, "height": 0.0}
    def _get(tag):
        el = child(xf1d, tag)
        return float(el.text) if el is not None and el.text else 0.0
    bx, by = _get("BeginX"), _get("BeginY")
    ex, ey = _get("EndX"),   _get("EndY")
    x = min(bx, ex) * scale
    w = abs(ex - bx) * scale
    h = abs(ey - by) * scale
    y = (page_height - max(by, ey)) * scale
    return {"x": x, "y": y, "width": w, "height": h}


# ─────────────────────────────────────────────────────────────
# BUCKET → TYPE STRING
# ─────────────────────────────────────────────────────────────

BUCKET_TO_TYPE = {
    "sequenceFlows": "sequenceFlow",
    "messageFlows":  "messageFlow",
    "association":   "association",
}


# ─────────────────────────────────────────────────────────────
# OUTPUT SKELETON
# ─────────────────────────────────────────────────────────────

def empty_output_skeleton() -> dict:
    return {
        "metadata": {},
        "overview": {},
        "flowObjects": {
            "startEvent":        [],
            "endEvent":          [],
            "intermediateEvent": [],
            "gateway":           [],
            "task":              [],
            "subprocess":        [],
        },
        "artifacts": {
            "dataobject": [],
            "datastore":  [],
            "annotation": [],
        },
        "connector": {
            "sequenceFlows": [],
            "association":   [],
            "messageFlows":  [],
        },
        "swimlanes": {
            "pools": [],
            "lanes": [],
        },
    }


# ─────────────────────────────────────────────────────────────
# METADATA EXTRACTION
# ─────────────────────────────────────────────────────────────

def extract_metadata(root, file_path=None) -> dict:
    """Bangun metadata dari VisioDocument root."""
    metadata: dict = {
        "id":            None,
        "name":          None,
        "version":       None,
        "author":        None,
        "created":       None,
        "modified":      None,
        "sourceFormat":  "vdx",
        "sourceTool":    "Visio",
        "parserVersion": "1.0.0",
    }

    doc_props = child(root, "DocumentProperties")
    if doc_props is not None:
        creator = child(doc_props, "Creator")
        if creator is not None and creator.text:
            metadata["author"] = creator.text.strip()
        saved = child(doc_props, "TimeSaved")
        if saved is not None and saved.text:
            metadata["modified"] = saved.text.strip()

    if file_path is not None:
        fp = Path(file_path)
        metadata["name"] = fp.name
        metadata["id"]   = fp.stem
        try:
            stat = os.stat(fp)
            birth = getattr(stat, "st_birthtime", None)
            ts = birth if birth is not None else stat.st_ctime
            metadata["created"] = datetime.fromtimestamp(ts).isoformat()
            if metadata["modified"] is None:
                metadata["modified"] = datetime.fromtimestamp(stat.st_mtime).isoformat()
        except Exception:
            pass

    return metadata


# ─────────────────────────────────────────────────────────────
# OVERVIEW BUILDER
# ─────────────────────────────────────────────────────────────

def build_overview(parsed_result: dict) -> dict:
    """Mendukung key camelCase maupun lowercase — identik dengan new_bpmn."""
    fo  = parsed_result.get("flowObjects") or {}
    con = parsed_result.get("connector")   or {}
    art = parsed_result.get("artifacts")   or {}
    sw  = parsed_result.get("swimlanes")   or {}

    sp_list = fo.get("subprocess", [])

    return {
        "flowObjects": {
            "startEvent":        len(fo.get("startEvent",        fo.get("startevent",        []))),
            "endEvent":          len(fo.get("endEvent",          fo.get("endevent",          []))),
            "intermediateEvent": len(fo.get("intermediateEvent", fo.get("intermediateevent", []))),
            "gateway":           len(fo.get("gateway", [])),
            "task":              len(fo.get("task",    [])),
            "subprocess":        len(sp_list),
        },
        "connector": {
            "messageFlows":  len(con.get("messageFlows",  [])),
            "sequenceFlows": len(con.get("sequenceFlows", [])),
            "association":   len(con.get("association",   [])),
        },
        "artifacts": {
            "dataObject": len(art.get("dataObject", art.get("dataobject", []))),
            "dataStore":  len(art.get("dataStore",  art.get("datastore",  []))),
            "annotation": len(art.get("annotation", [])),
        },
        "swimlanes": {
            "pools": len(sw.get("pools", [])),
            "lanes": len(sw.get("lanes", [])),
        },
        "nested": sum(
            1 for sp in sp_list
            if sp.get("hierarchy") and
               any(sp["hierarchy"].get("flowObjects", {}).values())
        ),
    }


# ─────────────────────────────────────────────────────────────
# BASE NODE BUILDER (shared by all flowObject parsers)
# ─────────────────────────────────────────────────────────────

def base_node(
    shape,
    type_: str,
    sub_type: str,
    incoming: list,
    outgoing: list,
    page_height: float,
    pools: list,
    lanes: list,
) -> dict:
    """
    Bangun dict node standar untuk flowObject.
    Dipanggil oleh setiap parse_X() function.
    Import lazy untuk menghindari circular dependency.
    """
    from .extendedAttribute import build_extension_elements
    from .swimlanes import resolve_membership

    return {
        "id":      gen_id(shape),
        "name":    get_text(shape),
        "type":    type_,
        "subType": sub_type,
        "incoming": incoming,
        "outgoing": outgoing,
        "documentation": None,
        "extensionElements": build_extension_elements(shape),
        "position": {"bounds": to_bounds(get_xform(shape), page_height)},
        "properties": resolve_membership(shape, page_height, pools, lanes),
    }
