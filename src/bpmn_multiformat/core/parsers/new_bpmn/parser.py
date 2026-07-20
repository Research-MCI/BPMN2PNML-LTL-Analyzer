"""
parser.py
=========
Entry point utama untuk BPMN Multi-Format Parser (new_bpmn).

Mengintegrasikan semua sub-parser:
  - metadata      : helper.extract_metadata
  - swimlanes     : swimlanes.parse_swimlanes
  - flowObjects   : startEvent, endEvent, intermediateEvent, gateway, task, subprocess
  - artifacts     : artifacts.parse_artifacts
  - connector     : connector.parse_connectors
  - extendedAttr  : extendedAttribute.parse_extended_attribute_definitions

Output JSON schema (sesuai output_standart.json):
{
    "metadata": {...},
    "flowObjects": {
        "startEvent": [...],
        "endEvent": [...],
        "intermediateEvent": [...],
        "gateway": [...],
        "task": [...],
        "subprocess": [...]
    },
    "artifacts": {
        "dataobject": [...],
        "datastore": [...],
        "annotation": [...]
    },
    "connector": {
        "sequenceFlows": [...],
        "association": [...],
        "messageFlows": [...]
    },
    "swimlanes": {
        "pools": [...],
        "lanes": [...]
    }
}
"""

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Optional, Union


# ─────────────────────────────────────────────────────────────
# NAMESPACE BPMN
# ─────────────────────────────────────────────────────────────

_NS_BPMN = "http://www.omg.org/spec/BPMN/20100524/MODEL"


def _bpmn(tag: str) -> str:
    return "{%s}%s" % (_NS_BPMN, tag)


# ─────────────────────────────────────────────────────────────
# HELPER: kumpulkan process ID yang di-call oleh callActivity
# ─────────────────────────────────────────────────────────────

def _collect_called_process_ids(root: ET.Element) -> set:
    """
    Cari semua calledElement dari <callActivity> di setiap <process>.

    Dipakai untuk:
    1. Mengecualikan process target dari top-level flowObjects parser
    2. Menjadikannya hierarchy dari callActivity (pola Bonita)
    """
    called: set = set()
    for process in root.findall(_bpmn("process")):
        for child in process:
            loc = child.tag.split("}")[-1].lower() if "}" in child.tag else child.tag.lower()
            if loc == "callactivity":
                called_el = child.attrib.get("calledElement", "")
                if called_el:
                    called.add(called_el)
    return called


# ─────────────────────────────────────────────────────────────
# MAIN PARSER
# ─────────────────────────────────────────────────────────────

def parse(
    file_path: Union[str, Path],
    sibling_roots: Optional[List[ET.Element]] = None
) -> dict:
    """
    Parse file BPMN dan kembalikan representasi JSON terstandarisasi.

    Parameters
    ----------
    file_path : str | Path
        Path ke file BPMN utama yang akan di-parse.
    sibling_roots : List[ET.Element] | None
        List dari root XML file BPMN lain yang diupload bersamaan.
        Digunakan untuk resolve callActivity yang mereferensikan process di file lain
        (seperti Bizagi Reusable Sub-Process).

    Returns
    -------
    dict
        Representasi JSON lengkap dari diagram BPMN.
    """
    file_path = Path(file_path)

    # ── 1. Parse XML ──────────────────────────────────────────
    tree = ET.parse(str(file_path))
    root = tree.getroot()

    # ── 3. Import semua sub-parser ────────────────────────────
    from .element.helper import build_shape_index, extract_metadata, build_overview
    from .element.extendedAttribute import parse_extended_attribute_definitions
    from .element.swimlanes import parse_swimlanes, parse_lanes
    from .element.startEvent import parse_start_events_all
    from .element.endEvent import parse_end_events_all
    from .element.intermediateEvent import parse_intermediate_events_all
    from .element.gateway import parse_gateways_all
    from .element.task import parse_tasks_all
    from .element.subprocess import parse_subprocesses_all
    from .element.artifacts import parse_artifacts
    from .element.connector import parse_connectors

    # ── 4. Pre-build shared indexes ───────────────────────────
    shape_index = build_shape_index(root)

    # ── 5. Extended attribute definitions (dari collaboration) ─
    collab = root.find(_bpmn("collaboration"))
    definitions = {}
    if collab is not None:
        definitions = parse_extended_attribute_definitions(collab)

    # ── 6. swimlanes (pools + lanes) — dibutuhkan oleh parser lain ──
    swimlanes_data = parse_swimlanes(root, definitions)
    lanes = swimlanes_data["lanes"]

    # ── 7. Metadata ───────────────────────────────────────────
    metadata = extract_metadata(root, file_path)

    # ── 7b. Kumpulkan called_process_ids ─────────────────────
    # Process yang di-call via calledElement (pola Bonita) tidak boleh
    # muncul di top-level flowObjects — hanya menjadi hierarchy callActivity.
    called_process_ids = _collect_called_process_ids(root)

    # ── 8. flowObjects ────────────────────────────────────────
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

    # ── 9. artifacts ──────────────────────────────────────────
    artifacts = parse_artifacts(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids
    )

    # ── 10. connector ─────────────────────────────────────────
    connectors = parse_connectors(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids
    )

    # ── 11. Filter pools yang merupakan called process ────────
    if called_process_ids:
        swimlanes_data["pools"] = [
            p for p in swimlanes_data.get("pools", [])
            if p.get("processRef", "") not in called_process_ids
        ]

    # ── 12. Rakit output ─────────────────────────────────────
    # Buat result sementara untuk menghitung overview
    _result_tmp = {
        "flowObjects": flow_objects,
        "artifacts":   artifacts,
        "connector":   connectors,
        "swimlanes":   swimlanes_data,
    }

    # ── 13. Rakit output final dengan urutan sesuai output_standart.json ──
    # overview ditempatkan tepat setelah metadata
    return {
        "metadata":    metadata,
        "overview":    build_overview(_result_tmp),
        "flowObjects": flow_objects,
        "artifacts":   artifacts,
        "connector":   connectors,
        "swimlanes":   swimlanes_data,
    }


# ─────────────────────────────────────────────────────────────
# HELPER: parse dari string XML (untuk testing / API payload)
# ─────────────────────────────────────────────────────────────

def parse_from_string(
    xml_content: str,
    filename: str = "unnamed.bpmn",
    sibling_roots: Optional[List[ET.Element]] = None,
) -> dict:
    """
    Parse BPMN dari string XML (tanpa membaca file).

    Parameters
    ----------
    xml_content          : isi file BPMN utama sebagai string
    filename             : nama file fiktif (untuk metadata.name)
    sibling_roots        : list process root eksternal untuk callActivity

    Returns
    -------
    dict — sama seperti parse()
    """
    from .element.helper import build_shape_index, extract_metadata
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

    root = ET.fromstring(xml_content)
    return parse_from_etree_internal(root, filename, sibling_roots)

# ─────────────────────────────────────────────────────────────
# HELPER: parse dari ElementTree (untuk internal reuse)
# ─────────────────────────────────────────────────────────────

def parse_from_etree_internal(
    root: ET.Element,
    filename: str = "unnamed.bpmn",
    sibling_roots: Optional[List[ET.Element]] = None
) -> dict:
    """
    Sama dengan parse_from_string, tetapi menerima input yang sudah di-parse ke ET.Element.
    """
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

    shape_index = build_shape_index(root)

    collab = root.find(_bpmn("collaboration"))
    definitions = {}
    if collab is not None:
        definitions = parse_extended_attribute_definitions(collab)

    swimlanes_data = parse_swimlanes(root, definitions)
    lanes = swimlanes_data["lanes"]

    # metadata tanpa file_path (name dari filename parameter)
    metadata = extract_metadata(root, file_path=None)
    metadata["name"] = filename

    # called_process_ids
    called_process_ids = _collect_called_process_ids(root)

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

    artifacts  = parse_artifacts(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids
    )
    connectors = parse_connectors(
        root, definitions, lanes, shape_index,
        called_process_ids=called_process_ids
    )

    if called_process_ids:
        swimlanes_data["pools"] = [
            p for p in swimlanes_data.get("pools", [])
            if p.get("processRef", "") not in called_process_ids
        ]

    # Buat result sementara untuk menghitung overview
    _result_tmp = {
        "flowObjects": flow_objects,
        "artifacts":   artifacts,
        "connector":   connectors,
        "swimlanes":   swimlanes_data,
    }

    # overview ditempatkan tepat setelah metadata
    return {
        "metadata":    metadata,
        "overview":    build_overview(_result_tmp),
        "flowObjects": flow_objects,
        "artifacts":   artifacts,
        "connector":   connectors,
        "swimlanes":   swimlanes_data,
    }
