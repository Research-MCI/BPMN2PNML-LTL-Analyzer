"""
bpmn2pnml-ltl-analyzer
======================

Library terpadu untuk analisis model proses bisnis dari BPMN hingga verifikasi
formal berbasis LTL. Menggabungkan tiga modul inti menjadi satu paket:

1. **Multi-format parser** — .bpmn / .xpdl / .vdx  →  BPMN-JSON terstandarisasi.
2. **Petri Net converter** — BPMN-JSON  →  PNML (Petri Net Markup Language).
3. **LTL analysis**        — deteksi deadlock/livelock pada BPMN-JSON *dan* PNML,
   lalu pemeriksaan konsistensi antar-representasi (kuadran confusion-matrix).

Contoh singkat
--------------
>>> import bpmn2pnml_ltl as bp
>>> report = bp.run_pipeline("model.bpmn")
>>> report["comparison"]["quadrant"]
'Q2'

Atau per-modul:

>>> bpmn_json = bp.parse_file("model.bpmn")
>>> pnml      = bp.convert_to_pnml(bpmn_json)
>>> result    = bp.analyze_pnml(pnml)
>>> result.is_safe
True
"""

from .pipeline import (
    SUPPORTED_EXTENSIONS,
    parse_string,
    parse_file,
    convert_to_pnml,
    analyze_pnml,
    analyze_bpmn_json,
    cross_validate,
    run_pipeline,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "SUPPORTED_EXTENSIONS",
    "parse_string",
    "parse_file",
    "convert_to_pnml",
    "analyze_pnml",
    "analyze_bpmn_json",
    "cross_validate",
    "run_pipeline",
]
