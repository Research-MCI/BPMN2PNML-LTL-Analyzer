from datetime import datetime
import uuid

from bpmn_multiformat.core.standardizer.constants import DEFAULT_VERSION, SUPPORTED_FORMATS
from bpmn_multiformat.core.standardizer.validator import validate_standard_json
from bpmn_multiformat.core.standardizer.mapper import map_to_standard_schema
from bpmn_multiformat.core.standardizer.id_resolver import resolve_conflicts
from bpmn_multiformat.core.standardizer.adapter_native import adapt_native_bpmn

# Adapter dispatcher placeholder (bisa dikembangkan ke format lain)
ADAPTER_DISPATCHER = {
    "native_bpmn": adapt_native_bpmn,
    # "bpmn_xml": adapt_bpmn_xml,
    # "xpdl": adapt_xpdl,
}

def generate_metadata(format: str, source_tool: str) -> dict:
    return {
        "id": str(uuid.uuid4()),
        "name": "Generated Process",
        "version": DEFAULT_VERSION,
        "author": "AutoParser",
        "created": datetime.utcnow().isoformat(),
        "modified": datetime.utcnow().isoformat(),
        "source_format": format,
        "source_tool": source_tool,
        "parser_version": "0.1.0"
    }

def standardize(parsed_data: dict, format: str, source_tool: str, debug: bool = False) -> dict:
    if format not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported format: {format}")

    # Step 1: Adapt
    adapter = ADAPTER_DISPATCHER.get(format)
    if not adapter:
        raise ValueError(f"No adapter found for format: {format}")
    adapted_data = adapter(parsed_data)
    if debug:
        print(">> Adapted Data:", adapted_data)

    # Step 2: Map
    mapped_data = map_to_standard_schema(adapted_data)
    if debug:
        print(">> Mapped Data:", mapped_data)

    # Step 3: Resolve ID conflicts
    resolved_data = resolve_conflicts(mapped_data)
    if debug:
        print(">> Resolved Data:", resolved_data)

    # Step 4a: Patch empty/missing collaboration
    if "collaboration" not in resolved_data or not resolved_data["collaboration"]:
        resolved_data["collaboration"] = {
            "id": f"collab_{uuid.uuid4()}",
            "participants": [],
            "messageFlows": []
        }

    # Step 4b: Tambahkan metadata sebelum validasi
    resolved_data["metadata"] = generate_metadata(format, source_tool)

    # Step 5: Validasi hasil akhir
    validate_standard_json(resolved_data)

    return resolved_data
