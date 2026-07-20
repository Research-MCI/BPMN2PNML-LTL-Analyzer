"""
Confusion-matrix quadrant classification (skeleton).

Each analyzed model yields two independent verdicts — one from the BPMN-JSON
analysis and one from the PetriNet (PNML) analysis. A model is "clean" for a
representation when that representation produced no critical defect, and
"defect" otherwise. The pair of verdicts maps to one of four quadrants.

IMPORTANT: the backend never assumes BPMN is automatically correct — both
verdicts are produced independently. Aggregating many models into the actual
confusion matrix is done at the thesis/analysis layer, not here; this module
only labels a single model.
"""

from enum import Enum


class Verdict(str, Enum):
    CLEAN = "clean"     # no critical defect found for this representation
    DEFECT = "defect"   # at least one critical defect found


class Quadrant(str, Enum):
    """The four confusion-matrix cells (BPMN verdict × PNML verdict)."""
    BPMN_CLEAN_PNML_CLEAN = "bpmn_clean_pnml_clean"     # ✓ / ✓
    BPMN_CLEAN_PNML_DEFECT = "bpmn_clean_pnml_defect"   # ✓ / ✗  (rare; supported anyway)
    BPMN_DEFECT_PNML_CLEAN = "bpmn_defect_pnml_clean"   # ✗ / ✓  (defect lost in conversion)
    BPMN_DEFECT_PNML_DEFECT = "bpmn_defect_pnml_defect" # ✗ / ✗


def classify(bpmn_verdict: Verdict, pnml_verdict: Verdict) -> Quadrant:
    """Map a pair of per-representation verdicts to a quadrant."""
    mapping = {
        (Verdict.CLEAN, Verdict.CLEAN): Quadrant.BPMN_CLEAN_PNML_CLEAN,
        (Verdict.CLEAN, Verdict.DEFECT): Quadrant.BPMN_CLEAN_PNML_DEFECT,
        (Verdict.DEFECT, Verdict.CLEAN): Quadrant.BPMN_DEFECT_PNML_CLEAN,
        (Verdict.DEFECT, Verdict.DEFECT): Quadrant.BPMN_DEFECT_PNML_DEFECT,
    }
    return mapping[(bpmn_verdict, pnml_verdict)]
