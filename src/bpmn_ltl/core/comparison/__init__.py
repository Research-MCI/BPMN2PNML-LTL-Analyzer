"""
Comparison Package (scaffold).

Cross-validation between the BPMN-JSON verdict and the PetriNet (PNML) verdict
for a single model, plus the 4-quadrant confusion-matrix labelling.
"""

from .quadrant import Verdict, Quadrant, classify
from .cross_validator import CrossValidator

__all__ = [
    "Verdict",
    "Quadrant",
    "classify",
    "CrossValidator",
]
