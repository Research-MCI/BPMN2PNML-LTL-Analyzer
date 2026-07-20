"""
parser.py  (new_xpdl)
=====================
Entry point utama untuk XPDL v2 Parser.

Mengintegrasikan semua sub-parser:
  - metadata      : helper.extract_metadata
  - swimlanes     : swimlanes.parse_swimlanes
  - flowObjects   : startEvent, endEvent, intermediateEvent, gateway, task, subprocess
  - artifacts     : artifacts.parse_artifacts
  - connector     : connector.parse_connectors

Perbedaan dari new_bpmn/parser.py:
  - Namespace: XPDL (http://www.wfmc.org/2009/XPDL2.2)
  - Tidak ada <collaboration> → definitions selalu {}
  - called_process_ids dari SubFlow.Id (bukan calledElement di BPMN)
  - Pool filtering: pakai Pool.Process (= processRef) bukan processRef atribut
"""

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Optional, Union

_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


# ─────────────────────────────────────────────────────────────
# HELPER: kumpulkan WorkflowProcess.Id yang di-call oleh SubFlow
# ─────────────────────────────────────────────────────────────

def _collect_called_process_ids(root: ET.Element) -> set:
    """
    Cari semua SubFlow.Id dari <Activity><Implementation><SubFlow Id="...">
    di setiap WorkflowProcess.

    WorkflowProcess yang Id-nya cocok dengan SubFlow.Id akan dikecualikan
    dari top-level parsing (mereka menjadi hierarchy callActivity).

    Catatan: Jika SubFlow.Id kosong (artinya belum di-assign process target),
    diabaikan.
    """
    called: set = set()

    wf_processes = root.find(_xpdl("WorkflowProcesses"))
    if wf_processes is None:
        wf_processes = root.find("WorkflowProcesses")
    if wf_processes is None:
        return called

    for wp in wf_processes:
        if _local(wp.tag) != "WorkflowProcess":
            continue
        activities_elem = wp.find(_xpdl("Activities"))
        if activities_elem is None:
            activities_elem = wp.find("Activities")
        if activities_elem is None:
            continue

        for act in activities_elem:
            if _local(act.tag) != "Activity":
                continue
            impl = act.find(_xpdl("Implementation")) or act.find("Implementation")
            if impl is None:
                continue
            sub_flow = impl.find(_xpdl("SubFlow")) or impl.find("SubFlow")
            if sub_flow is None:
                continue
            sf_id = sub_flow.attrib.get("Id", "").strip()
            if sf_id:
                called.add(sf_id)

    return called


# ─────────────────────────────────────────────────────────────
# MAIN PARSER
# ─────────────────────────────────────────────────────────────

def parse(
    file_path: Union[str, Path],
    sibling_roots: Optional[List[ET.Element]] = None
) -> dict:
    """
    Parse file XPDL dan kembalikan representasi JSON terstandarisasi.

    Parameters
    ----------
    file_path      : Path ke file XPDL yang akan di-parse.
    sibling_roots  : List root ET dari file XPDL lain (untuk resolve SubFlow cross-file).

    Returns
    -------
    dict — representasi JSON lengkap dari diagram XPDL.
    """
    file_path = Path(file_path)

    tree = ET.parse(str(file_path))
    root = tree.getroot()

    return _parse_internal(root, file_path=file_path, sibling_roots=sibling_roots)


# ─────────────────────────────────────────────────────────────
# HELPER: parse dari string XML
# ─────────────────────────────────────────────────────────────

def parse_from_string(
    xml_content: str,
    filename: str = "unnamed.xpdl",
    sibling_roots: Optional[List[ET.Element]] = None,
) -> dict:
    root = ET.fromstring(xml_content)
    result = _parse_internal(root, file_path=None, sibling_roots=sibling_roots)
    result["metadata"]["name"] = filename
    return result


# ─────────────────────────────────────────────────────────────
# HELPER: parse dari ET.Element (untuk reuse internal)
# ─────────────────────────────────────────────────────────────

def parse_from_etree_internal(
    root: ET.Element,
    filename: str = "unnamed.xpdl",
    sibling_roots: Optional[List[ET.Element]] = None
) -> dict:
    result = _parse_internal(root, file_path=None, sibling_roots=sibling_roots)
    result["metadata"]["name"] = filename
    return result


# ─────────────────────────────────────────────────────────────
# INTERNAL: logika parse utama
# ─────────────────────────────────────────────────────────────

def _parse_internal(
    root: ET.Element,
    file_path: Optional[Path] = None,
    sibling_roots: Optional[List[ET.Element]] = None
) -> dict:
    from .element.helper import build_shape_index, extract_metadata, build_overview
    from .element.extendedAttribute import parse_extended_attribute_definitions
    from .element.swimlanes import parse_swimlanes
    from .element.startEvent import parse_start_events_all
    from .element.endEvent import parse_end_events_all
    from .element.intermediateEvent import parse_intermediate_events_all
    from .element.gateway import parse_gateways_all
    from .element.task import parse_tasks_all
    from .element.subprocess import parse_subprocesses_all
    from .element.artifacts import parse_artifacts
    from .element.connector import parse_connectors

    # ── 1. Shape index (posisi semua elemen) ──────────────────
    shape_index = build_shape_index(root)

    # ── 2. Definitions: XPDL tidak pakai bizagi namespace → {}
    definitions = {}  # selalu kosong di XPDL

    # ── 3. Swimlanes (pools + lanes) ──────────────────────────
    swimlanes_data = parse_swimlanes(root, definitions)
    lanes = swimlanes_data["lanes"]

    # ── 4. Metadata ───────────────────────────────────────────
    metadata = extract_metadata(root, file_path)

    # ── 5. Kumpulkan called process IDs (SubFlow pattern) ─────
    called_process_ids = _collect_called_process_ids(root)

    # ── 6. Flow Objects ───────────────────────────────────────
    start_events = parse_start_events_all(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids
    )
    end_events = parse_end_events_all(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids
    )
    intermediate = parse_intermediate_events_all(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids
    )
    gateways = parse_gateways_all(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids
    )
    tasks = parse_tasks_all(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids
    )
    subprocesses = parse_subprocesses_all(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids,
        sibling_roots=sibling_roots
    )

    flow_objects = {
        "startEvent":        start_events.get("startEvent", []),
        "endEvent":          end_events.get("endEvent", []),
        "intermediateEvent": intermediate.get("intermediateEvent", []),
        "gateway":           gateways.get("gateway", []),
        "task":              tasks.get("task", []),
        "subprocess":        subprocesses.get("subprocess", []),
    }

    # ── 7. Artifacts ──────────────────────────────────────────
    artifacts = parse_artifacts(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids
    )

    # ── 8. Connectors ─────────────────────────────────────────
    connectors = parse_connectors(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids
    )

    # ── 9. Filter pools yang merupakan called process ─────────
    # Pool.Process == WorkflowProcess.Id yang sudah menjadi hierarchy SubFlow
    if called_process_ids:
        swimlanes_data["pools"] = [
            p for p in swimlanes_data.get("pools", [])
            if p.get("processRef", "") not in called_process_ids
        ]

    # ── 10. Rakit output ──────────────────────────────────────
    _result_tmp = {
        "flowObjects": flow_objects,
        "artifacts":   artifacts,
        "connector":   connectors,
        "swimlanes":   swimlanes_data,
    }

    return {
        "metadata":    metadata,
        "overview":    build_overview(_result_tmp),
        "flowObjects": flow_objects,
        "artifacts":   artifacts,
        "connector":   connectors,
        "swimlanes":   swimlanes_data,
    }
