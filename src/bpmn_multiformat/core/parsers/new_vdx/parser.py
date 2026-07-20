import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Optional, Union

from .element.helper import (
    NS, classify, read_page_height, index_connects, build_io_maps,
    extract_metadata, empty_output_skeleton, build_overview,
)
from .element.swimlanes         import parse_swimlanes
from .element.startEvent        import parse_start_events_all
from .element.endEvent          import parse_end_events_all
from .element.intermediateEvent import parse_intermediate_events_all
from .element.gateway           import parse_gateways_all
from .element.task              import parse_tasks_all
from .element.subprocess        import parse_subprocesses_all
from .element.artifacts         import parse_artifacts
from .element.connector         import parse_connectors


# ─────────────────────────────────────────────────────────────
# ENTRY POINT UTAMA
# ─────────────────────────────────────────────────────────────

def parse(file_path: Union[str, Path]) -> dict:
    """
    Parse file .vdx dan kembalikan JSON terstandarisasi.
    Signature identik dengan new_bpmn/parser.py::parse() untuk konsistensi.

    Parameters
    ----------
    file_path : str | Path
        Path ke file Visio BPMN (.vdx).

    Returns
    -------
    dict
        Representasi JSON lengkap sesuai output_standart.json.
    """
    file_path = Path(file_path)
    root = ET.parse(str(file_path)).getroot()
    return _parse_root(root, file_path)


# ─────────────────────────────────────────────────────────────
# ENTRY POINT UNTUK API (identik pola new_bpmn)
# ─────────────────────────────────────────────────────────────

def parse_from_etree_internal(
    root: ET.Element,
    filename: str = "unnamed.vdx",
    sibling_roots: Optional[List[ET.Element]] = None,
) -> dict:
    """
    Parse VDX dari ET.Element yang sudah di-parse (tanpa membaca file dari disk).
    Dipakai oleh API v2 yang menerima upload file via multipart/form-data.

    Parameters
    ----------
    root         : root element <VisioDocument> hasil ET.fromstring()
    filename     : nama file asli (untuk metadata.name)
    sibling_roots: tidak dipakai untuk VDX, dipertahankan agar signature konsisten
                   dengan new_bpmn.parse_from_etree_internal

    Returns
    -------
    dict — sama seperti parse()
    """
    result = _parse_root(root, file_path=None)
    result["metadata"]["name"] = filename
    result["metadata"]["id"]   = Path(filename).stem
    return result


# ─────────────────────────────────────────────────────────────
# INTERNAL PARSER
# ─────────────────────────────────────────────────────────────

def _parse_root(root, file_path=None) -> dict:
    # ── 1. Index Masters {master_id -> master_name} ──────────────
    masters_el = root.find(NS + "Masters")
    master_map = {
        m.get("ID"): m.get("Name")
        for m in (masters_el if masters_el is not None else [])
    }

    output = empty_output_skeleton()
    output["metadata"] = extract_metadata(root, file_path)

    # ── 2. Iterasi halaman ────────────────────────────────────────
    pages_el = root.find(NS + "Pages")
    if pages_el is None:
        output["overview"] = build_overview(output)
        return output

    for page in pages_el:
        shapes_el   = page.find(NS + "Shapes")
        connects_el = page.find(NS + "Connects")
        if shapes_el is None:
            continue   # halaman kosong (mis. Page 2 di file uji)

        page_height = read_page_height(page)

        # ── 3. Classify top-level shapes ─────────────────────────
        # Hasilkan (shape, kind, master_name) — hanya shape ber-Master BPMN
        nodes = []
        for s in shapes_el:
            mid   = s.get("Master")
            mname = master_map.get(mid)
            if mname is None:
                continue            # shape tanpa Master → dekorasi, skip
            kind = classify(mname)
            if kind == "unknown":
                continue
            nodes.append((s, kind, mname))

        # ── 4. Pools & lanes dulu (dibutuhkan untuk containment) ─
        pool_shapes    = [s for s, k, _ in nodes if k == "pool"]
        lane_shapes    = [s for s, k, _ in nodes if k == "lane"]
        swimlanes_data = parse_swimlanes(pool_shapes, lane_shapes, page_height)
        pools = swimlanes_data["pools"]
        lanes = swimlanes_data["lanes"]

        # ── 5. Connectivity ───────────────────────────────────────
        endpoints                  = index_connects(connects_el)
        incoming_map, outgoing_map = build_io_maps(endpoints)

        # ── 6. Argumen bersama untuk semua parser flowObject ─────
        common = dict(
            master_map=master_map,
            incoming_map=incoming_map,
            outgoing_map=outgoing_map,
            page_height=page_height,
            pools=pools,
            lanes=lanes,
        )

        # ── 7. Flow objects ───────────────────────────────────────
        output["flowObjects"]["startEvent"] += parse_start_events_all(
            [s for s, k, _ in nodes if k == "startEvent"], **common
        )["startEvent"]

        output["flowObjects"]["endEvent"] += parse_end_events_all(
            [s for s, k, _ in nodes if k == "endEvent"], **common
        )["endEvent"]

        output["flowObjects"]["intermediateEvent"] += parse_intermediate_events_all(
            [s for s, k, _ in nodes if k == "intermediateEvent"], **common
        )["intermediateEvent"]

        output["flowObjects"]["gateway"] += parse_gateways_all(
            [s for s, k, _ in nodes if k == "gateway"], **common
        )["gateway"]

        output["flowObjects"]["task"] += parse_tasks_all(
            [s for s, k, _ in nodes if k == "task"], **common
        )["task"]

        output["flowObjects"]["subprocess"] += parse_subprocesses_all(
            [s for s, k, _ in nodes if k == "subprocess"], **common
        )["subprocess"]

        # ── 8. Artifacts ──────────────────────────────────────────
        art_shapes = [
            s for s, k, _ in nodes
            if k in ("artifact_dataobject", "artifact_datastore", "artifact_annotation")
        ]
        art = parse_artifacts(art_shapes, master_map, incoming_map, outgoing_map,
                              page_height, pools, lanes)
        output["artifacts"]["dataobject"] += art["dataobject"]
        output["artifacts"]["datastore"]  += art["datastore"]
        output["artifacts"]["annotation"] += art["annotation"]

        # ── 9. Connectors ─────────────────────────────────────────
        conn_shapes = [s for s, k, _ in nodes if k == "connector"]
        conn = parse_connectors(conn_shapes, master_map, endpoints, page_height)
        output["connector"]["sequenceFlows"] += conn["sequenceFlows"]
        output["connector"]["messageFlows"]  += conn["messageFlows"]
        output["connector"]["association"]   += conn["association"]

        # ── 10. Swimlanes ─────────────────────────────────────────
        output["swimlanes"]["pools"] += pools
        output["swimlanes"]["lanes"] += lanes

    # ── 11. Overview ──────────────────────────────────────────────
    output["overview"] = build_overview(output)
    return output
