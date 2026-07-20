from typing import Dict, List, Optional

from .helper import (
    normalize_master, base_node, gen_id, classify,
    build_overview, index_connects, build_io_maps, NS,
)


# ─────────────────────────────────────────────────────────────
# TABEL MARKER sub-process
# ─────────────────────────────────────────────────────────────

# Urutan penting: "event" sebelum yang lain karena "Collapsed Sub-Process Event"
SUBPROC_MARKERS = [
    ("event",               "eventSubProcess"),
    ("ad-hoc",              "adHocSubProcess"),
    ("transaction",         "transaction"),
    ("standard loop",       "standardLoop"),
    ("multi-instance loop", "multiInstanceLoop"),
    ("compensation",        "compensation"),
]


# ─────────────────────────────────────────────────────────────
# HELPER – derive subType & isCollapsed
# ─────────────────────────────────────────────────────────────

def _derive_subprocess(master_name: str):
    m         = normalize_master(master_name)
    collapsed = "collapsed" in m
    sub       = next((s for kw, s in SUBPROC_MARKERS if kw in m), "subProcess")
    return sub, collapsed


# ─────────────────────────────────────────────────────────────
# EMPTY HIERARCHY (untuk collapsed / kosong)
# ─────────────────────────────────────────────────────────────

def empty_hierarchy(metadata=None) -> dict:
    """Struktur hierarchy minimal untuk collapsed sub-process."""
    return {
        "metadata":    metadata,
        "flowObjects": {
            "startEvent": [], "endEvent": [], "intermediateEvent": [],
            "gateway":    [], "task":     [], "subprocess":        [],
        },
        "Artifacts": {"dataobject": [], "datastore": [], "annotation": []},
        "Connector": {"sequenceFlows": [], "messageFlows": [], "association": []},
        "Swimlanes": None,
    }


# ─────────────────────────────────────────────────────────────
# PARSE SUBGRAPH (expanded sub-process)
# ─────────────────────────────────────────────────────────────

def parse_subgraph(
    child_shapes: List,
    master_map: Dict[str, str],
    page_height: float,
    pools: list,
    lanes: list,
) -> dict:
    """
    Parse child shapes dari expanded sub-process sebagai sub-diagram.
    Catatan: di dalam group Visio tidak ada <Connects> → incoming/outgoing kosong.
    """
    from .startEvent      import parse_start_events
    from .endEvent        import parse_end_events
    from .intermediateEvent import parse_intermediate_events
    from .gateway         import parse_gateways
    from .task            import parse_tasks
    from .artifacts       import parse_artifacts

    # Pisahkan berdasarkan kategori
    kind_map: Dict[str, List] = {}
    for s in child_shapes:
        mname = master_map.get(s.get("Master", ""), "")
        kind  = classify(mname)
        kind_map.setdefault(kind, []).append(s)

    # Tidak ada <Connects> di dalam group → empty maps
    endpoints    = {}
    incoming_map: Dict[str, List] = {}
    outgoing_map: Dict[str, List] = {}

    common = dict(
        master_map=master_map,
        incoming_map=incoming_map,
        outgoing_map=outgoing_map,
        page_height=page_height,
        pools=pools,
        lanes=lanes,
    )

    hierarchy = empty_hierarchy()
    hierarchy["flowObjects"]["startEvent"] = parse_start_events(
        kind_map.get("startEvent", []), **common)
    hierarchy["flowObjects"]["endEvent"] = parse_end_events(
        kind_map.get("endEvent", []), **common)
    hierarchy["flowObjects"]["intermediateEvent"] = parse_intermediate_events(
        kind_map.get("intermediateEvent", []), **common)
    hierarchy["flowObjects"]["gateway"] = parse_gateways(
        kind_map.get("gateway", []), **common)
    hierarchy["flowObjects"]["task"] = parse_tasks(
        kind_map.get("task", []), **common)

    # Artifact di dalam subprocess
    art_shapes = (
        kind_map.get("artifact_dataobject", []) +
        kind_map.get("artifact_datastore",  []) +
        kind_map.get("artifact_annotation", [])
    )
    art = parse_artifacts(art_shapes, master_map, incoming_map, outgoing_map,
                          page_height, pools, lanes)
    hierarchy["Artifacts"] = art

    return hierarchy


# ─────────────────────────────────────────────────────────────
# PARSE SUBPROCESSES
# ─────────────────────────────────────────────────────────────

def parse_subprocesses(
    shapes: List,
    master_map: Dict[str, str],
    incoming_map: Dict[str, List],
    outgoing_map: Dict[str, List],
    page_height: float,
    pools: list,
    lanes: list,
) -> List[dict]:
    """Parse list shape ber-Master '*Sub-Process*' menjadi list subprocess dict."""
    results = []
    for s in shapes:
        mname   = master_map.get(s.get("Master", ""), "")
        node_id = s.get("ID", "")
        sub, collapsed = _derive_subprocess(mname)

        node = base_node(
            shape=s,
            type_="subProcess",
            sub_type=sub,
            incoming=incoming_map.get(node_id, []),
            outgoing=outgoing_map.get(node_id, []),
            page_height=page_height,
            pools=pools,
            lanes=lanes,
        )

        # Cek apakah ada child shape ber-Master (expanded sub-process)
        inner_el = s.find(NS + "Shapes")
        child_bpmn: List = []
        if inner_el is not None:
            child_bpmn = [
                c for c in inner_el
                if c.get("Master") and
                   classify(master_map.get(c.get("Master", ""), "")) != "unknown"
            ]

        if child_bpmn and not collapsed:
            node["hierarchy"] = parse_subgraph(
                child_bpmn, master_map, page_height, pools, lanes
            )
        else:
            node["hierarchy"] = empty_hierarchy()

        results.append(node)
    return results


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_subprocesses_all(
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
        {"subprocess": [...]}
    """
    return {
        "subprocess": parse_subprocesses(
            shapes, master_map, incoming_map, outgoing_map, page_height, pools, lanes
        )
    }
