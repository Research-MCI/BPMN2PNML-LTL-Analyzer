from typing import Dict, List

from .helper import gen_id, get_text, get_xform, to_bounds, classify
from .extendedAttribute import build_extension_elements


# ─────────────────────────────────────────────────────────────
# TABEL MAPPING kategori → (art_type, bucket)
# ─────────────────────────────────────────────────────────────

ARTIFACT_TYPE_MAP: Dict[str, tuple] = {
    "artifact_dataobject": ("dataObject", "dataobject"),
    "artifact_datastore":  ("dataStore",  "datastore"),
    "artifact_annotation": ("annotation", "annotation"),
}


# ─────────────────────────────────────────────────────────────
# HELPER – parse satu artifact shape
# ─────────────────────────────────────────────────────────────

def _parse_one_artifact(
    s,
    art_type: str,
    page_height: float,
    pools: list,
    lanes: list,
) -> dict:
    node: dict = {
        "id":      gen_id(s),
        "name":    get_text(s),
        "type":    art_type,
        "subType": None,
        "incoming": [],
        "outgoing": [],
        "documentation": None,
        "position": {"bounds": to_bounds(get_xform(s), page_height)},
    }
    if art_type == "annotation":
        # annotation: extensionElements kosong dict, tanpa properties
        node["extensionElements"] = {}
    else:
        from .swimlanes import resolve_membership
        node["extensionElements"] = build_extension_elements(s)
        node["properties"] = resolve_membership(s, page_height, pools, lanes)
    return node


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_artifacts(
    shapes: List,
    master_map: Dict[str, str],
    incoming_map: Dict[str, List],
    outgoing_map: Dict[str, List],
    page_height: float,
    pools: list,
    lanes: list,
) -> dict:
    """
    Parse semua shape artifact menjadi {"dataobject": [...], "datastore": [...], "annotation": [...]}.

    Parameters
    ----------
    shapes      : list shape ber-Master artifact (sudah difilter dari orchestrator)
    master_map  : {master_id -> master_name}
    incoming_map, outgoing_map : tidak dipakai untuk artifact (selalu []),
                                 dipertahankan agar signature konsisten dengan modul lain.
    page_height : tinggi halaman dalam inci
    pools, lanes: untuk resolve_membership
    """
    result: dict = {"dataobject": [], "datastore": [], "annotation": []}

    for s in shapes:
        mname = master_map.get(s.get("Master", ""), "")
        kind  = classify(mname)
        if kind not in ARTIFACT_TYPE_MAP:
            continue
        art_type, bucket = ARTIFACT_TYPE_MAP[kind]
        result[bucket].append(_parse_one_artifact(s, art_type, page_height, pools, lanes))

    return result
