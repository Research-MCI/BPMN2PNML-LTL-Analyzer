"""
Parsers Package

Provides parsing functionality for the two source representations:
- PNML (Petri Net Markup Language)  → PetriNet
- BPMN-JSON (Multi-Format Parser)   → BpmnGraph
"""

from .pnml_parser import (
    PNMLParser,
    PNMLParseError,
    PNMLStructureError,
    PNMLValidationError,
    PNMLElementError,
    PNMLFileError
)
from .bpmn_parser import (
    BpmnJsonParser,
    extract_model_id,
    BpmnParseError,
    BpmnStructureError,
    BpmnElementError,
)

# Convenience function for quick parsing
def parse_pnml_file(file_path: str):
    """
    Quick parse PNML file
    
    Args:
        file_path: Path to PNML file
    
    Returns:
        PetriNet object
    
    Example:
        >>> from bpmn_ltl.core.parsers import parse_pnml_file
        >>> net = parse_pnml_file("model.pnml")
    """
    parser = PNMLParser()
    return parser.parse_file(file_path)


def parse_pnml_string(xml_content: str):
    """
    Quick parse PNML string
    
    Args:
        xml_content: PNML XML content
    
    Returns:
        PetriNet object
    
    Example:
        >>> from bpmn_ltl.core.parsers import parse_pnml_string
        >>> net = parse_pnml_string(xml_string)
    """
    parser = PNMLParser()
    return parser.parse_string(xml_content)


def parse_bpmn_json(bpmn_json: dict):
    """
    Quick parse a BPMN-JSON dict into a BpmnGraph.

    Example:
        >>> from bpmn_ltl.core.parsers import parse_bpmn_json
        >>> graph = parse_bpmn_json(json_dict)
    """
    parser = BpmnJsonParser()
    return parser.parse(bpmn_json)


__all__ = [
    # PNML
    "PNMLParser",
    "parse_pnml_file",
    "parse_pnml_string",
    "PNMLParseError",
    "PNMLStructureError",
    "PNMLValidationError",
    "PNMLElementError",
    "PNMLFileError",
    # BPMN-JSON
    "BpmnJsonParser",
    "parse_bpmn_json",
    "extract_model_id",
    "BpmnParseError",
    "BpmnStructureError",
    "BpmnElementError",
]