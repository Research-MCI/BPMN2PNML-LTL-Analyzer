"""
BPMN-JSON parser exceptions.

Mirrors the structure of ``bpmn_ltl.core.parsers.pnml_parser.exceptions`` so both
parsers raise a comparable hierarchy.
"""

from typing import Optional


class BpmnParseError(Exception):
    """Base error for BPMN-JSON parsing failures."""

    def __init__(self, message: str, details: Optional[dict] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class BpmnStructureError(BpmnParseError):
    """Raised when the JSON is missing required structure (e.g. no ``result``)."""


class BpmnElementError(BpmnParseError):
    """Raised when an individual flow object / connector is malformed."""
