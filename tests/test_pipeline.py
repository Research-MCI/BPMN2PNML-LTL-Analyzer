"""
End-to-end tests for the bpmn2pnml-ltl-analyzer pipeline.

Runs the full chain (parse → convert → analyze → cross-validate) against a real
BPMN fixture and asserts the shape/consistency of each stage's output.
"""
import os

import pytest

import bpmn2pnml_ltl as bp

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "sample_model.bpmn")


@pytest.fixture(scope="module")
def bpmn_json():
    return bp.parse_file(FIXTURE)


def test_supported_extensions():
    assert bp.SUPPORTED_EXTENSIONS == (".bpmn", ".xpdl", ".vdx")


def test_parse_produces_bpmn_json(bpmn_json):
    assert isinstance(bpmn_json, dict)
    assert "flowObjects" in bpmn_json
    assert "connector" in bpmn_json


def test_convert_produces_pnml(bpmn_json):
    pnml = bp.convert_to_pnml(bpmn_json)
    assert pnml.lstrip().startswith("<?xml")
    assert "<pnml" in pnml
    assert "<net" in pnml


def test_analyze_pnml_returns_result(bpmn_json):
    pnml = bp.convert_to_pnml(bpmn_json)
    result = bp.analyze_pnml(pnml)
    assert hasattr(result, "summary")
    assert "total_errors" in result.summary


def test_analyze_bpmn_json_returns_result(bpmn_json):
    result = bp.analyze_bpmn_json(bpmn_json)
    assert hasattr(result, "summary")
    assert "total_errors" in result.summary


def test_cross_validate_shape(bpmn_json):
    pnml = bp.convert_to_pnml(bpmn_json)
    report = bp.cross_validate(bpmn_json, pnml)
    comparison = report["comparison"]
    assert set(comparison) >= {
        "bpmn_verdict", "pnml_verdict", "quadrant", "agreement", "per_defect",
    }
    assert comparison["bpmn_verdict"] in ("clean", "defect")
    assert comparison["pnml_verdict"] in ("clean", "defect")
    # agreement must be consistent with the two verdicts
    assert comparison["agreement"] == (
        comparison["bpmn_verdict"] == comparison["pnml_verdict"]
    )


def test_run_pipeline_end_to_end():
    report = bp.run_pipeline(FIXTURE)
    assert report["source_file"] == FIXTURE
    assert isinstance(report["bpmn_json"], dict)
    assert report["pnml"].lstrip().startswith("<?xml")
    assert "comparison" in report
    assert "bpmn_result" in report
    assert "pnml_result" in report
