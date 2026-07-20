from typing import Dict, List

from .helper import (
    normalize_master, gen_id, get_text,
    local_to_page, connector_bounds,
    child, lname, SCALE,
)
from .extendedAttribute import build_extension_elements


# ─────────────────────────────────────────────────────────────
# TABEL MAPPING master -> (bucket, type, subType)
# ─────────────────────────────────────────────────────────────

CONNECTOR_MAP: Dict[str, tuple] = {
    "sequence flow":                 ("sequenceFlows", "sequenceFlow", "none"),
    "sequence flow (conditional)":   ("sequenceFlows", "sequenceFlow", "conditional"),
    "sequence flow (default)":       ("sequenceFlows", "sequenceFlow", "default"),
    "message flow":                  ("messageFlows",  "messageFlow",  "none"),
    "association":                   ("association",   "association",  "none"),
    "association (one direction)":   ("association",   "association",  "one"),
    "association (both directions)": ("association",   "association",  "both"),
}


# ─────────────────────────────────────────────────────────────
# HELPER – extract waypoints dari Geom / XForm1D
# ─────────────────────────────────────────────────────────────

def _extract_waypoints(shape, page_height: float, scale: float = SCALE) -> List[dict]:
    """
    Kembalikan list {"x": float, "y": float} waypoints konektor (piksel, top-left).
    Sumber: Geom MoveTo/LineTo jika ada, fallback ke BeginX/Y - EndX/Y dari XForm1D.
    """
    xf1d = child(shape, "XForm1D")
    geom = child(shape, "Geom")
    pts: List[dict] = []

    if geom is not None and xf1d is not None:
        for row in geom:
            tag = lname(row.tag)
            if tag in ("MoveTo", "LineTo", "EllipticalArcTo"):
                pts.append(local_to_page(row, xf1d, page_height, scale))
    elif xf1d is not None:
        # Fallback: garis lurus antara Begin dan End
        def _get(tag):
            el = child(xf1d, tag)
            return float(el.text) if el is not None and el.text else 0.0
        bx, by = _get("BeginX"), _get("BeginY")
        ex, ey = _get("EndX"),   _get("EndY")
        pts = [
            {"x": bx * scale, "y": (page_height - by) * scale},
            {"x": ex * scale, "y": (page_height - ey) * scale},
        ]

    # Deduplikasi titik berurutan yang sama persis
    deduped: List[dict] = []
    for p in pts:
        if not deduped or deduped[-1] != p:
            deduped.append(p)
    return deduped


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_connectors(
    shapes: List,
    master_map: Dict[str, str],
    endpoints: Dict[str, dict],
    page_height: float,
    scale: float = SCALE,
) -> dict:
    """
    Parse semua shape konektor menjadi {"sequenceFlows": [...], "messageFlows": [...], "association": [...]}.

    Parameters
    ----------
    shapes      : list shape ber-Master konektor (sudah difilter dari orchestrator)
    master_map  : {master_id -> master_name}
    endpoints   : {connector_id -> {"source": node_id, "target": node_id}}
    page_height : tinggi halaman dalam inci (untuk flip-Y)
    scale       : faktor skala inci→piksel (default SCALE=96)
    """
    result: dict = {"sequenceFlows": [], "messageFlows": [], "association": []}

    for s in shapes:
        mname  = master_map.get(s.get("Master", ""), "")
        m      = normalize_master(mname)
        config = CONNECTOR_MAP.get(m)
        if config is None:
            continue

        bucket, type_str, sub = config
        node_id = s.get("ID", "")
        ep      = endpoints.get(node_id, {"source": "", "target": ""})

        node = {
            "id":      gen_id(s),
            "name":    get_text(s),
            "type":    type_str,
            "subType": sub,
            "incoming": [ep["source"]] if ep.get("source") else [],
            "outgoing": [ep["target"]] if ep.get("target") else [],
            "documentation": None,
            "extensionElements": build_extension_elements(s),
            "position": {
                "waypoints": _extract_waypoints(s, page_height, scale),
                "bounds":    connector_bounds(s, page_height, scale),
            },
            "properties": {
                "pool_processRef": None,
                "lane_id":         None,
                "label":           get_text(s),
            },
        }
        result[bucket].append(node)

    return result
