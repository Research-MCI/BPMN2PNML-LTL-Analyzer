from typing import Dict, List

from .helper import normalize_master, base_node
from .startEvent import EVENT_TRIGGERS, _derive_event_subtype


# ─────────────────────────────────────────────────────────────
# PARSE INTERMEDIATE EVENTS
# ─────────────────────────────────────────────────────────────

def parse_intermediate_events(
    shapes: List,
    master_map: Dict[str, str],
    incoming_map: Dict[str, List],
    outgoing_map: Dict[str, List],
    page_height: float,
    pools: list,
    lanes: list,
) -> List[dict]:
    """
    Parse list shape ber-Master 'Intermediate *' menjadi list intermediate event dict.

    Logika type
    -----------
    - "(Throwing)" ada di nama Master → type = "intermediateThrowEvent"
    - Selain itu                      → type = "intermediateCatchEvent"

    Wrapper key di output["flowObjects"] tetap "intermediateEvent" (identik new_bpmn).
    """
    results = []
    for s in shapes:
        mname   = master_map.get(s.get("Master", ""), "")
        node_id = s.get("ID", "")
        m       = normalize_master(mname)

        # Deteksi arah: throw atau catch
        direction    = "Throw" if "(throwing)" in m else "Catch"
        element_type = f"intermediate{direction}Event"

        node = base_node(
            shape=s,
            type_=element_type,
            sub_type=_derive_event_subtype(mname, s),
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

def parse_intermediate_events_all(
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
        {"intermediateEvent": [...]}   ← wrapper key sama persis dengan new_bpmn
    """
    return {
        "intermediateEvent": parse_intermediate_events(
            shapes, master_map, incoming_map, outgoing_map, page_height, pools, lanes
        )
    }
