from typing import Dict, List

from .helper import base_node
from .startEvent import _derive_event_subtype


# ─────────────────────────────────────────────────────────────
# PARSE END EVENTS
# ─────────────────────────────────────────────────────────────

def parse_end_events(
    shapes: List,
    master_map: Dict[str, str],
    incoming_map: Dict[str, List],
    outgoing_map: Dict[str, List],
    page_height: float,
    pools: list,
    lanes: list,
) -> List[dict]:
    """
    Parse list shape ber-Master 'End *' menjadi list endEvent dict.

    Notes
    -----
    - endEvent selalu outgoing=[] (titik akhir proses).
    - incoming diambil dari incoming_map berdasarkan shape ID Visio.
    """
    results = []
    for s in shapes:
        mname   = master_map.get(s.get("Master", ""), "")
        node_id = s.get("ID", "")
        node = base_node(
            shape=s,
            type_="endEvent",
            sub_type=_derive_event_subtype(mname, s),
            incoming=incoming_map.get(node_id, []),
            outgoing=[],
            page_height=page_height,
            pools=pools,
            lanes=lanes,
        )
        results.append(node)
    return results


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_end_events_all(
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
        {"endEvent": [...]}
    """
    return {
        "endEvent": parse_end_events(
            shapes, master_map, incoming_map, outgoing_map, page_height, pools, lanes
        )
    }
