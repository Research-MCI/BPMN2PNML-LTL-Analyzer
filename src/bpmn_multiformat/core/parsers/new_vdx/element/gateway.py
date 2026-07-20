from typing import Dict, List, Optional

from .helper import normalize_master, get_prop, base_node


# ─────────────────────────────────────────────────────────────
# HELPER – derive subType gateway dari nama Master
# ─────────────────────────────────────────────────────────────

def _derive_gateway_subtype(master_name: str, shape) -> str:
    m = normalize_master(master_name)
    # Urutan penting: "exclusive event gateway" lebih spesifik dari "exclusive"
    if "event" in m and "gateway" in m:
        return "eventBasedGateway"
    if "parallel" in m:
        return "parallelGateway"
    if "inclusive" in m:
        return "inclusiveGateway"
    if "complex" in m:
        return "complexGateway"
    if "exclusive" in m or m == "gateway":
        return "exclusiveGateway"
    # Fallback ke Prop jika Master generik
    return get_prop(shape, "BpmnGatewayType") or "exclusiveGateway"


# ─────────────────────────────────────────────────────────────
# PARSE GATEWAYS
# ─────────────────────────────────────────────────────────────

def parse_gateways(
    shapes: List,
    master_map: Dict[str, str],
    incoming_map: Dict[str, List],
    outgoing_map: Dict[str, List],
    page_height: float,
    pools: list,
    lanes: list,
) -> List[dict]:
    """Parse list shape ber-Master '*Gateway*' menjadi list gateway dict."""
    results = []
    for s in shapes:
        mname   = master_map.get(s.get("Master", ""), "")
        node_id = s.get("ID", "")
        node = base_node(
            shape=s,
            type_="gateway",
            sub_type=_derive_gateway_subtype(mname, s),
            incoming=incoming_map.get(node_id, []),
            outgoing=outgoing_map.get(node_id, []),
            page_height=page_height,
            pools=pools,
            lanes=lanes,
        )
        results.append(node)
    return results


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_gateways_all(
    shapes: List,
    master_map: Dict[str, str],
    incoming_map: Dict[str, List],
    outgoing_map: Dict[str, List],
    page_height: float,
    pools: list,
    lanes: list,
) -> dict:
    """
    Wrapper entry point.

    Returns
    -------
    dict
        {"gateway": [...]}
    """
    return {
        "gateway": parse_gateways(
            shapes, master_map, incoming_map, outgoing_map, page_height, pools, lanes
        )
    }
