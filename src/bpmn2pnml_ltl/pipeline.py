"""
End-to-end pipeline: BPMN → PNML → LTL analysis (+ cross-validation).

Orkestrasi tiga modul inti menjadi satu alur tunggal:

    Modul 1  Multi-format parser  : .bpmn/.xpdl/.vdx  → BPMN-JSON (dict)
    Modul 2  Petri Net converter  : BPMN-JSON          → PNML (str)
    Modul 3  LTL analysis         : PNML & BPMN-JSON    → AnalysisResult + kuadran

Setiap fungsi di bawah dapat dipakai berdiri sendiri (per-modul) atau
digabung lewat :func:`run_pipeline` untuk menjalankan seluruh rantai sekaligus.
"""
from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

# ── Modul 1 — Multi-format parser (BPMN-MultiFormat-Parser) ──────────────────
# Ketiga parser mengekspos signature seragam: (root, filename, sibling_roots).
from bpmn_multiformat.core.parsers.new_bpmn.parser import parse_from_etree_internal as _parse_bpmn
from bpmn_multiformat.core.parsers.new_xpdl.parser import parse_from_etree_internal as _parse_xpdl
from bpmn_multiformat.core.parsers.new_vdx.parser import parse_from_etree_internal as _parse_vdx

# ── Modul 2 — Petri Net converter (BPMN-PetriNet-Convert) ────────────────────
from bpmn_petrinet.core.parsers import parse_json_to_bpmn_diagram
from bpmn_petrinet.core.transformers import TransformationEngine
from bpmn_petrinet.core.exporters import PNMLExporterNoGraphics

# ── Modul 3 — LTL analysis (BPMN-LTL-Analysis) ───────────────────────────────
from bpmn_ltl.core.parsers import parse_pnml_string, parse_bpmn_json
from bpmn_ltl.core.analyzers import LTLAnalysisEngine, BpmnLTLEngine
from bpmn_ltl.core.comparison import CrossValidator
from bpmn_ltl.core.models import AnalysisResult


# Dispatcher parser berdasarkan ekstensi file.
_PARSER_DISPATCH = {
    ".bpmn": _parse_bpmn,
    ".xpdl": _parse_xpdl,
    ".vdx": _parse_vdx,
}

SUPPORTED_EXTENSIONS = tuple(_PARSER_DISPATCH.keys())


# ─────────────────────────────────────────────────────────────────────────────
# Modul 1 — Parsing multi-format → BPMN-JSON
# ─────────────────────────────────────────────────────────────────────────────

def parse_string(
    xml_content: str,
    filename: str = "model.bpmn",
    sibling_roots: Optional[List[ET.Element]] = None,
) -> Dict[str, Any]:
    """
    Parse konten XML BPMN/XPDL/VDX (string) menjadi BPMN-JSON terstandarisasi.

    Parser dipilih otomatis dari ekstensi ``filename`` (.bpmn/.xpdl/.vdx).
    Default ke parser BPMN bila ekstensi tidak dikenal.

    Args:
        xml_content:   isi file sebagai string.
        filename:      nama file (dipakai untuk memilih parser & metadata).
        sibling_roots: root proses eksternal untuk resolusi callActivity (opsional).

    Returns:
        dict — BPMN-JSON (flowObjects, connector, swimlanes, artifacts, ...).
    """
    ext = os.path.splitext(filename)[-1].lower()
    parser = _PARSER_DISPATCH.get(ext, _parse_bpmn)
    root = ET.fromstring(xml_content)
    return parser(root, filename, sibling_roots)


def parse_file(
    file_path: str,
    sibling_files: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Baca file BPMN/XPDL/VDX dari disk lalu parse menjadi BPMN-JSON.

    Args:
        file_path:     path ke file utama (.bpmn/.xpdl/.vdx).
        sibling_files: daftar path file tambahan (mis. subproses callActivity).

    Returns:
        dict — BPMN-JSON.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    sibling_roots: Optional[List[ET.Element]] = None
    if sibling_files:
        sibling_roots = []
        for sib_path in sibling_files:
            with open(sib_path, "r", encoding="utf-8") as sf:
                sibling_roots.append(ET.fromstring(sf.read()))

    return parse_string(content, os.path.basename(file_path), sibling_roots)


# ─────────────────────────────────────────────────────────────────────────────
# Modul 2 — Konversi BPMN-JSON → PNML
# ─────────────────────────────────────────────────────────────────────────────

def convert_to_pnml(
    bpmn_json: Dict[str, Any],
    original_filename: str = "model.bpmn",
) -> str:
    """
    Konversi BPMN-JSON menjadi PNML (Petri Net Markup Language) string.

    Pipeline: BPMN-JSON → BPMNDiagram → PetriNet → PNML.

    Args:
        bpmn_json:         BPMN-JSON hasil :func:`parse_file` / :func:`parse_string`.
        original_filename: nama sumber (metadata; tidak memengaruhi hasil).

    Returns:
        str — konten PNML (tanpa graphics).
    """
    diagram = parse_json_to_bpmn_diagram(bpmn_json)
    petri_net = TransformationEngine().transform(diagram)
    return PNMLExporterNoGraphics(petri_net).export_to_string()


# ─────────────────────────────────────────────────────────────────────────────
# Modul 3 — Analisis LTL
# ─────────────────────────────────────────────────────────────────────────────

def analyze_pnml(pnml_content: str) -> AnalysisResult:
    """
    Analisis LTL atas representasi Petri Net (PNML): deteksi deadlock/livelock.

    Args:
        pnml_content: konten PNML string.

    Returns:
        AnalysisResult — daftar error + ringkasan (lihat ``.to_dict()``).
    """
    petri_net = parse_pnml_string(pnml_content)
    return LTLAnalysisEngine().analyze(petri_net)


def _wrap_for_ltl(bpmn_json: Dict[str, Any], filename: str = "model.bpmn") -> Dict[str, Any]:
    """
    Normalisasi BPMN-JSON ke bentuk dokumen yang diharapkan analyzer BPMN
    (Modul 3): ``{"result": <parsed_data>, "filename": ...}``.

    Menerima baik output mentah parser (flowObjects di level atas) maupun yang
    sudah dibungkus ``{"result": ...}``.
    """
    if isinstance(bpmn_json, dict) and isinstance(bpmn_json.get("result"), dict):
        return bpmn_json
    return {"result": bpmn_json, "filename": filename}


def analyze_bpmn_json(bpmn_json: Dict[str, Any], filename: str = "model.bpmn") -> AnalysisResult:
    """
    Analisis LTL langsung atas representasi BPMN-JSON (graph-based).

    Args:
        bpmn_json: BPMN-JSON hasil parser (mentah atau berbungkus ``result``).
        filename:  nama sumber untuk penurunan model_id bila metadata tak lengkap.

    Returns:
        AnalysisResult.
    """
    graph = parse_bpmn_json(_wrap_for_ltl(bpmn_json, filename))
    return BpmnLTLEngine().analyze(graph)


def cross_validate(
    bpmn_json: Dict[str, Any],
    pnml_content: str,
    filename: str = "model.bpmn",
) -> Dict[str, Any]:
    """
    Analisis dual (BPMN-JSON vs PNML) + pemeriksaan konsistensi antar-representasi.

    Menjalankan analisis LTL pada kedua representasi model yang sama, lalu
    membandingkannya menjadi verdict per-representasi, agreement per-jenis-defect,
    dan kuadran confusion-matrix (Q1–Q4).

    Args:
        bpmn_json:    BPMN-JSON.
        pnml_content: PNML hasil konversi dari BPMN-JSON yang sama.

    Returns:
        dict — {"bpmn_result", "pnml_result", "comparison"}.
    """
    bpmn_result = analyze_bpmn_json(bpmn_json, filename)
    pnml_result = analyze_pnml(pnml_content)
    comparison = CrossValidator().compare(bpmn_result, pnml_result)
    return {
        "bpmn_result": bpmn_result.to_dict(),
        "pnml_result": pnml_result.to_dict(),
        "comparison": comparison,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Rantai penuh — satu pemanggilan
# ─────────────────────────────────────────────────────────────────────────────

def run_pipeline(
    file_path: str,
    sibling_files: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Jalankan seluruh rantai dari sebuah file model tunggal:

        parse → convert → analyze (BPMN & PNML) → cross-validate

    Args:
        file_path:     path file .bpmn/.xpdl/.vdx.
        sibling_files: file subproses tambahan (opsional).

    Returns:
        dict — {
            "source_file", "bpmn_json", "pnml",
            "bpmn_result", "pnml_result", "comparison"
        }.
    """
    filename = os.path.basename(file_path)
    bpmn_json = parse_file(file_path, sibling_files)
    pnml = convert_to_pnml(bpmn_json, filename)
    dual = cross_validate(bpmn_json, pnml, filename)
    return {
        "source_file": file_path,
        "bpmn_json": bpmn_json,
        "pnml": pnml,
        **dual,
    }
