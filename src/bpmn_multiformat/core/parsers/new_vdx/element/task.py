from typing import Dict, List, Optional, Tuple

from .helper import normalize_master, base_node


# ─────────────────────────────────────────────────────────────
# TABEL MAPPING subType dan loop marker
# ─────────────────────────────────────────────────────────────

# Urutan penting: frasa lebih spesifik lebih dulu
TASK_SUBTYPES = [
    ("task user",    "userTask"),
    ("task service", "serviceTask"),
    ("task receive", "receiveTask"),
    ("task send",    "sendTask"),
    ("task script",  "scriptTask"),
    ("task manual",  "manualTask"),
    ("task business","businessRuleTask"),
    ("user",         "userTask"),
    ("service",      "serviceTask"),
    ("reception",    "receiveTask"),
    ("receive",      "receiveTask"),
    ("send",         "sendTask"),
    ("script",       "scriptTask"),
    ("manual",       "manualTask"),
    ("business",     "businessRuleTask"),
]

LOOP_MARKERS = [
    ("standard loop",       "standardLoop"),
    ("multi-instance loop", "multiInstanceLoop"),
    ("compensation",        "compensation"),
]


# ─────────────────────────────────────────────────────────────
# HELPER – derive subType + loop marker
# ─────────────────────────────────────────────────────────────

def _derive_task(master_name: str) -> Tuple[str, Optional[str]]:
    m       = normalize_master(master_name)
    subtype = next((st for kw, st in TASK_SUBTYPES if kw in m), "task")
    loop    = next((lt for kw, lt in LOOP_MARKERS  if kw in m), None)
    return subtype, loop


# ─────────────────────────────────────────────────────────────
# PARSE TASKS
# ─────────────────────────────────────────────────────────────

def parse_tasks(
    shapes: List,
    master_map: Dict[str, str],
    incoming_map: Dict[str, List],
    outgoing_map: Dict[str, List],
    page_height: float,
    pools: list,
    lanes: list,
) -> List[dict]:
    """Parse list shape ber-Master '*Task*' menjadi list task dict."""
    results = []
    for s in shapes:
        mname   = master_map.get(s.get("Master", ""), "")
        node_id = s.get("ID", "")
        subtype, loop = _derive_task(mname)

        node = base_node(
            shape=s,
            type_="task",
            sub_type=subtype,
            incoming=incoming_map.get(node_id, []),
            outgoing=outgoing_map.get(node_id, []),
            page_height=page_height,
            pools=pools,
            lanes=lanes,
        )
        if loop:
            node["properties"]["label"] = loop

        results.append(node)
    return results


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_tasks_all(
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
        {"task": [...]}
    """
    return {
        "task": parse_tasks(
            shapes, master_map, incoming_map, outgoing_map, page_height, pools, lanes
        )
    }
