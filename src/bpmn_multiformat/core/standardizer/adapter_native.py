import uuid

def adapt_native_bpmn(parsed_native: dict) -> dict:
    elements = parsed_native.get("elements", {})
    flows = elements.get("flows", [])
    message_flows = parsed_native.get("flows_by_type", {}).get("message_flows", [])
    elements_by_id = parsed_native.get("elements_by_id", {})
    pools = parsed_native.get("pools", [])
    lanes = parsed_native.get("lanes", [])

    flow_elements = []
    flow_id_map = {}

    # Gabungkan activities, events, gateways
    for group, type_name in [("activities", "task"), ("events", "event"), ("gateways", "gateway")]:
        for el in elements.get(group, []):
            element_id = el.get("id")
            base = elements_by_id.get(element_id, {})

            fe = {
                "id": element_id,
                "name": el.get("name"),
                "type": type_name,
                "subType": el.get("event_type") or el.get("gateway_type") or "",
                "incoming": [],
                "outgoing": [],
                "properties": {
                    "pool_id": base.get("pool_id"),
                    "lane_id": base.get("lane_id"),
                },
                "documentation": base.get("documentation", ""),
                "extensionElements": {},
                "position": base.get("position", {})
            }
            flow_id_map[element_id] = fe
            flow_elements.append(fe)

    # Tambahkan sequence flows dan hubungkan incoming/outgoing
    for flow in flows:
        flow_id = flow.get("id")
        source = flow.get("source")
        target = flow.get("target")

        if source in flow_id_map:
            flow_id_map[source].setdefault("outgoing", []).append(flow_id)
        if target in flow_id_map:
            flow_id_map[target].setdefault("incoming", []).append(flow_id)

        flow_elements.append({
            "id": flow_id,
            "name": flow.get("name", ""),
            "type": flow.get("type", "sequence"),
            "subType": "",
            "incoming": [],
            "outgoing": [],
            "properties": {
                "label": flow.get("label")
            },
            "documentation": "",
            "extensionElements": {},
            "position": {}
        })

    # Siapkan messageFlows
    message_flows_data = []
    for msg in message_flows:
        message_flows_data.append({
            "id": msg.get("id"),
            "name": msg.get("name", ""),
            "sourceRef": msg.get("source"),
            "targetRef": msg.get("target"),
            "messageRef": None
        })

    # Bangun struktur lanes dan pools
    pool_map = {p["id"]: {"id": p["id"], "name": p["name"], "lanes": []} for p in pools}
    for lane in lanes:
        pool_id = lane.get("pool_id")
        if pool_id in pool_map:
            pool_map[pool_id]["lanes"].append({
                "id": lane["id"],
                "name": lane["name"],
                "flowNodeRefs": []
            })

    # Isi flowNodeRefs pada lanes
    for fe in flow_elements:
        pool_id = fe["properties"].get("pool_id")
        lane_id = fe["properties"].get("lane_id")
        if pool_id and lane_id and pool_id in pool_map:
            for lane in pool_map[pool_id]["lanes"]:
                if lane["id"] == lane_id:
                    lane["flowNodeRefs"].append(fe["id"])

    return {
        "collaboration": {},  # akan dipatch default di engine.py jika kosong
        "processes": [
            {
                "id": "process_1",
                "name": "Bizagi Process",
                "isExecutable": True,
                "processType": "private",
                "pools": list(pool_map.values()),
                "flowElements": flow_elements,
                "dataObjects": [],
                "messageFlows": message_flows_data,
                "associations": []
            }
        ],
        "diagrams": [],
        "extensions": {}
    }
