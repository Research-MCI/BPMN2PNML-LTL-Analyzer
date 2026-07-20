from typing import Dict, List, Optional

from .helper import gen_id, get_text, get_xform, to_bounds, SCALE
from .extendedAttribute import build_extension_elements


# ─────────────────────────────────────────────────────────────
# BAGIAN 1 – PARSE POOLS (CFF Container)
# ─────────────────────────────────────────────────────────────

def parse_pools(pool_shapes: List, page_height: float) -> List[dict]:
    """
    Parse list shape ber-Master 'CFF Container' menjadi list pool dict.

    Schema output setiap pool:
    {
        "id": str,
        "name": str | None,
        "processRef": str,
        "documentation": None,
        "extensionElements": {...},
        "position": {"bounds": {"x": float, "y": float, "width": float, "height": float}}
    }
    """
    results = []
    for s in pool_shapes:
        b = to_bounds(get_xform(s), page_height)
        results.append({
            "id":            gen_id(s, "Pool"),
            "name":          get_text(s),
            "processRef":    gen_id(s, "Process"),
            "documentation": None,
            "extensionElements": build_extension_elements(s),
            "position": {"bounds": b},
        })
    return results


# ─────────────────────────────────────────────────────────────
# BAGIAN 2 – PARSE LANES (Pool / Lane)
# ─────────────────────────────────────────────────────────────

def parse_lanes(lane_shapes: List, page_height: float, pools: List[dict]) -> List[dict]:
    """
    Parse list shape ber-Master 'Pool / Lane' menjadi list lane dict.
    pool_processRef ditentukan via containment geometris terhadap pools.

    Schema output setiap lane:
    {
        "id": str,
        "name": str | None,
        "pool_processRef": str | None,
        "documentation": None,
        "extensionElements": {...},
        "position": {"bounds": {"x": float, "y": float, "width": float, "height": float}}
    }
    """
    results = []
    for s in lane_shapes:
        b  = to_bounds(get_xform(s), page_height)
        cx = b["x"] + b["width"]  / 2
        cy = b["y"] + b["height"] / 2

        # Cari pool yang memuat pusat lane
        pool_ref = None
        for p in pools:
            pb = p["position"]["bounds"]
            if (pb["x"] <= cx <= pb["x"] + pb["width"] and
                    pb["y"] <= cy <= pb["y"] + pb["height"]):
                pool_ref = p["processRef"]
                break

        results.append({
            "id":              gen_id(s, "Lane"),
            "name":            get_text(s),
            "pool_processRef": pool_ref,
            "documentation":   None,
            "extensionElements": build_extension_elements(s),
            "position": {"bounds": b},
        })
    return results


# ─────────────────────────────────────────────────────────────
# BAGIAN 3 – ENTRY POINT utama
# ─────────────────────────────────────────────────────────────

def parse_swimlanes(
    pool_shapes: List,
    lane_shapes: List,
    page_height: float,
) -> dict:
    """
    Entry point swimlanes.

    Returns
    -------
    dict
        {"pools": [...], "lanes": [...]}
    """
    pools = parse_pools(pool_shapes, page_height)
    lanes = parse_lanes(lane_shapes, page_height, pools)
    return {"pools": pools, "lanes": lanes}


# ─────────────────────────────────────────────────────────────
# BAGIAN 4 – CONTAINMENT: resolve_membership
# ─────────────────────────────────────────────────────────────

def resolve_membership(
    shape,
    page_height: float,
    pools: List[dict],
    lanes: List[dict],
) -> dict:
    """
    Tentukan lane_id & pool_processRef via containment geometris.
    Pilih lane dengan luas terkecil yang masih memuat pusat shape.

    Returns
    -------
    dict
        {"pool_processRef": str | None, "lane_id": str | None, "label": str | None}
    """
    from .helper import get_xform, to_bounds, get_text

    xf = get_xform(shape)
    if xf is None:
        return {"pool_processRef": None, "lane_id": None, "label": None}

    b  = to_bounds(xf, page_height)
    cx = b["x"] + b["width"]  / 2
    cy = b["y"] + b["height"] / 2

    def inside(cx: float, cy: float, bounds: dict) -> bool:
        bx, by = bounds["x"], bounds["y"]
        return bx <= cx <= bx + bounds["width"] and by <= cy <= by + bounds["height"]

    # Lane terkecil yang memuat pusat
    matched_lane = None
    min_area = float("inf")
    for lane in lanes:
        lb   = lane["position"]["bounds"]
        area = lb["width"] * lb["height"]
        if inside(cx, cy, lb) and area < min_area:
            matched_lane = lane
            min_area     = area

    # Pool yang memuat pusat
    matched_pool = None
    for pool in pools:
        if inside(cx, cy, pool["position"]["bounds"]):
            matched_pool = pool
            break

    return {
        "pool_processRef": matched_pool["processRef"] if matched_pool else None,
        "lane_id":         matched_lane["id"]         if matched_lane else None,
        "label":           get_text(shape),
    }
