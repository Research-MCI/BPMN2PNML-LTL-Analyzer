"""
json_parser package — Adapter untuk parsed JSON v2 (BPMN-MultiFormat-Parser) → BPMNDiagram
"""
from .parser import parse_json_to_bpmn_diagram

__all__ = ["parse_json_to_bpmn_diagram"]
