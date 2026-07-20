from typing import Dict, List, Optional

from .helper import normalize_master, get_prop, base_node


# ─────────────────────────────────────────────────────────────
# EVENT TRIGGER TABLE (dipakai juga oleh intermediateEvent & endEvent)
# ─────────────────────────────────────────────────────────────

# Urutan penting: "parallel" sebelum "multiple" agar tidak salah deteksi.
# Nilai subType mengikuti format BPMN (local name EventDefinition tag)
# agar output VDX identik dengan output new_bpmn parser.
EVENT_TRIGGERS = [
    ("parallel",     "parallelMultipleEventDefinition"),
    ("multiple",     "multipleEventDefinition"),
    ("message",      "messageEventDefinition"),
    ("timer",        "timerEventDefinition"),
    ("error",        "errorEventDefinition"),
    ("signal",       "signalEventDefinition"),
    ("conditional",  "conditionalEventDefinition"),
    ("link",         "linkEventDefinition"),
    ("compensation", "compensateEventDefinition"),
    ("cancel",       "cancelEventDefinition"),
    ("terminate",    "terminateEventDefinition"),
]


# ─────────────────────────────────────────────────────────────
# HELPER – derive subType dari nama Master
# ─────────────────────────────────────────────────────────────

def _derive_event_subtype(master_name: str, shape) -> str:
    m = normalize_master(master_name)
    for kw, sub in EVENT_TRIGGERS:
        if kw in m:
            return sub
    # Fallback ke Prop jika Master generik
    return get_prop(shape, "BpmnTriggerOrResult") or "none"


# ─────────────────────────────────────────────────────────────
# PARSE START EVENTS
# ─────────────────────────────────────────────────────────────

def parse_start_events(
    shapes: List,
    master_map: Dict[str, str],
    incoming_map: Dict[str, List],
    outgoing_map: Dict[str, List],
    page_height: float,
    pools: list,
    lanes: list,
) -> List[dict]:
    """
    Parse list shape ber-Master 'Start *' menjadi list startEvent dict.

    Notes
    -----
    - startEvent selalu incoming=[] (titik awal proses).
    - outgoing diambil dari outgoing_map berdasarkan shape ID Visio.
    """
    results = []
    for s in shapes:
        mname   = master_map.get(s.get("Master", ""), "")
        node_id = s.get("ID", "")
        node = base_node(
            shape=s,
            type_="startEvent",
            sub_type=_derive_event_subtype(mname, s),
            incoming=[],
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

def parse_start_events_all(
    shapes: List,
    master_map: Dict[str, str],
    incoming_map: Dict[str, List],
    outgoing_map: Dict[str, List],
    page_height: float,
    pools: list,
    lanes: list,
) -> dict:
    """
    Wrapper entry point — konsisten dengan pola new_bpmn.

    Returns
    -------
    dict
        {"startEvent": [...]}
    """
    return {
        "startEvent": parse_start_events(
            shapes, master_map, incoming_map, outgoing_map, page_height, pools, lanes
        )
    }
