def map_to_standard_schema(parsed_data: dict) -> dict:
    """
    Mengubah struktur parsed_data menjadi format JSON unified.
    parsed_data diasumsikan sudah dalam bentuk dictionary hasil parsing per format.
    """
    return {
        "collaboration": parsed_data.get("collaboration", {}),
        "processes": [
            _map_process(p) for p in parsed_data.get("processes", [])
        ],
        "diagrams": parsed_data.get("diagrams", []),
        "extensions": parsed_data.get("extensions", {})
    }

def _map_process(process: dict) -> dict:
    return {
        "id": process.get("id"),
        "name": process.get("name"),
        "isExecutable": process.get("isExecutable", False),
        "processType": process.get("processType", "private"),
        "pools": process.get("pools", []),
        "flowElements": [
            _map_flow_element(el) for el in process.get("flowElements", [])
        ],
        "dataObjects": process.get("dataObjects", []),
        "messageFlows": process.get("messageFlows", []),
        "associations": process.get("associations", [])
    }

def _map_flow_element(element: dict) -> dict:
    return {
        "id": element.get("id"),
        "name": element.get("name"),
        "type": element.get("type"),
        "subType": element.get("subType"),
        "incoming": element.get("incoming", []),
        "outgoing": element.get("outgoing", []),
        "properties": element.get("properties", {}),
        "documentation": element.get("documentation", ""),
        "extensionElements": element.get("extensionElements", {}),
        "position": element.get("position", {})
    }
