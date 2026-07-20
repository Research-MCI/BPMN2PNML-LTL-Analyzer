"""
Runnable example for bpmn2pnml-ltl-analyzer.

Demonstrates the four common usage flows:
  Flow 1 — Full pipeline: BPMN -> convert PNML -> LTL analysis + cross-validation
  Flow 2 — LTL analysis for BPMN only (standardize → analyze)
  Flow 3 — LTL analysis on an existing PNML model
  Flow 4 — Convert BPMN → Petri Net (PNML) only

Usage:
    python examples/usage_example.py path/to/model.bpmn

If no path is given, it falls back to the bundled sample_model.bpmn.
"""
import json
import os
import sys

import bpmn2pnml_ltl as bp


def flow1_full_pipeline(src: str) -> None:
    print("=" * 70)
    print("FLOW 1 - Full pipeline (BPMN -> PNML -> LTL + cross-validation)")
    print("=" * 70)

    report = bp.run_pipeline(src)
    comparison = report["comparison"]
    print(f"PNML size     : {len(report['pnml'])} bytes")
    print(f"BPMN verdict  : {comparison['bpmn_verdict']}")
    print(f"PNML verdict  : {comparison['pnml_verdict']}")
    print(f"Quadrant      : {comparison['quadrant']}")
    print(f"Agreement     : {comparison['agreement']}")
    print(json.dumps(comparison["per_defect"], indent=2))


def flow2_bpmn_only(src: str) -> None:
    print("\n" + "=" * 70)
    print("FLOW 2 - LTL analysis for BPMN only (standardize -> analyze)")
    print("=" * 70)

    bpmn_json = bp.parse_file(src)
    result = bp.analyze_bpmn_json(bpmn_json)
    print(f"Is safe       : {result.is_safe}")
    print(f"Total errors  : {result.summary['total_errors']}")
    for err in result.errors:
        print(f" - {err.error_type} [{err.severity}] {err.message}")


def flow3_existing_pnml(pnml_path: str) -> None:
    print("\n" + "=" * 70)
    print("FLOW 3 - LTL analysis on an existing PNML model")
    print("=" * 70)

    with open(pnml_path, "r", encoding="utf-8") as f:
        pnml = f.read()
    result = bp.analyze_pnml(pnml)
    print(f"Is safe        : {result.is_safe}")
    print(f"Deadlock count : {result.summary['deadlock_count']}")
    print(f"Livelock count : {result.summary['livelock_count']}")
    for err in result.errors:
        print(f" - {err.error_type} [{err.severity}] {err.message}")


def flow4_convert_only(src: str, out_path: str) -> None:
    print("\n" + "=" * 70)
    print("FLOW 4 - Convert BPMN -> Petri Net (PNML) only")
    print("=" * 70)

    bpmn_json = bp.parse_file(src)
    pnml = bp.convert_to_pnml(bpmn_json)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(pnml)
    print(f"PNML written : {out_path} ({len(pnml)} bytes)")


if __name__ == "__main__":
    here = os.path.dirname(__file__)
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "sample_model.bpmn")
    pnml_out = os.path.join(here, "output_model.pnml")

    flow1_full_pipeline(src)
    flow2_bpmn_only(src)
    # Flow 4 first produces a PNML that Flow 3 then consumes.
    flow4_convert_only(src, pnml_out)
    flow3_existing_pnml(pnml_out)
