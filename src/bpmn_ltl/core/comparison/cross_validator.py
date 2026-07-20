"""
Cross-validator.

Compares the two ``AnalysisResult`` objects (BPMN-JSON vs PetriNet/PNML) for the
same model and produces a structured comparison: per-representation verdict,
per-defect-type agreement, and the overall confusion-matrix quadrant.

Verdict policy: a representation is DEFECT if it produced **any** error (critical
OR warning). This matters for Conditional Livelock, which is WARNING severity yet
must count as a detected defect (``AnalysisResult.is_safe`` ignores warnings).
"""

from typing import Any, Dict

from bpmn_ltl.core.models import AnalysisResult, ErrorType
from .quadrant import Verdict, classify


def verdict_of(result: AnalysisResult) -> Verdict:
    """DEFECT if the representation produced any error, else CLEAN."""
    return Verdict.DEFECT if len(result.errors) > 0 else Verdict.CLEAN


def _types_present(result: AnalysisResult):
    return {e.error_type for e in result.errors}


class CrossValidator:
    """Compare BPMN and PNML analysis results for one model."""

    def compare(
        self,
        bpmn_result: AnalysisResult,
        pnml_result: AnalysisResult,
    ) -> Dict[str, Any]:
        """Build a JSON-serialisable comparison report."""
        bpmn_verdict = verdict_of(bpmn_result)
        pnml_verdict = verdict_of(pnml_result)
        quadrant = classify(bpmn_verdict, pnml_verdict)

        bpmn_types = _types_present(bpmn_result)
        pnml_types = _types_present(pnml_result)

        per_defect: Dict[str, Any] = {}
        for et in ErrorType:
            in_bpmn = et in bpmn_types
            in_pnml = et in pnml_types
            per_defect[et.value] = {
                "bpmn": in_bpmn,
                "pnml": in_pnml,
                "agreement": in_bpmn == in_pnml,
            }

        return {
            "bpmn_verdict": bpmn_verdict.value,
            "pnml_verdict": pnml_verdict.value,
            "quadrant": quadrant.value,
            "agreement": bpmn_verdict == pnml_verdict,
            "per_defect": per_defect,
            "bpmn_error_count": len(bpmn_result.errors),
            "pnml_error_count": len(pnml_result.errors),
        }
