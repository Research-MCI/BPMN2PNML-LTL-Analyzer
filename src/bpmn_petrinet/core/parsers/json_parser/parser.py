"""
JSON Parser — Adapter: parsed JSON v2 (dari BPMN-MultiFormat-Parser) → BPMNDiagram

Dipakai oleh Alur 2 (Visual Convert):
    POST /api/v2/conversions/convert
    body: { model_id, filename }
        → fetch parsed_data dari MongoDB multi_parser
        → parse_json_to_bpmn_diagram(parsed_data)  ← modul ini
        → BPMNDiagram → TransformationEngine → pnml_content

Implementasi: wrapper tipis di atas BPMNDiagram.from_json()
"""
import logging
from typing import Optional

from bpmn_petrinet.core.models.json_model import BPMNDiagram

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def parse_json_to_bpmn_diagram(parsed_json: dict) -> BPMNDiagram:
    """
    Adapter utama: parsed JSON v2 → BPMNDiagram siap dipakai TransformationEngine.

    Args:
        parsed_json: doc['parsed_data'] dari MongoDB col parsed_bpmn_v2
                     (output dari BPMN-MultiFormat-Parser)

    Returns:
        BPMNDiagram dengan semua elemen dan flows ter-parse.

    Raises:
        TypeError:  jika parsed_json bukan dict
        ValueError: jika tidak ada startEvent atau sequenceFlow
    """
    if not isinstance(parsed_json, dict):
        raise TypeError(f"parsed_json harus dict, dapat: {type(parsed_json)}")

    logger.info("Parsing JSON v2 → BPMNDiagram via BPMNDiagram.from_json() ...")

    # Delegasi ke BPMNDiagram.from_json() — implementasi lengkap ada di sana
    diagram = BPMNDiagram.from_json(parsed_json)

    if not diagram.sequence_flows:
        raise ValueError("No sequence flows found in parsed JSON")

    if not diagram.start_events:
        logger.warning(
            "No start event found at the TOP LEVEL in parsed JSON. "
            "(May exist in a subprocess)"
        )

    if not diagram.end_events:
        logger.warning(
            "No end event found at the TOP LEVEL in parsed JSON. "
            "(May exist in a subprocess)"
        )

    logger.info(
        f"BPMNDiagram built: '{diagram.name}' | "
        f"{len(diagram.elements)} elements, {len(diagram.sequence_flows)} flows"
    )
    return diagram
