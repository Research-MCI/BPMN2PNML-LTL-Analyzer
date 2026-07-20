"""
connector.py  (new_xpdl)
========================
Parser untuk Sequence Flow dan Association XPDL.

Pemetaan:
  BPMN <sequenceFlow>  → XPDL <Transition From To> di <WorkflowProcess><Transitions>
  BPMN <association>   → XPDL <Association Source Target> di <Package><Associations>
  BPMN <messageFlow>   → tidak ada di XPDL → return []

Waypoints diambil dari ConnectorGraphicsInfos via edge_index.
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


from .helper import build_edge_index, find_lane_for_connector


def parse_sequence_flows(
    root: ET.Element,
    definitions: Dict[str, dict],
    edge_index: Optional[Dict[str, dict]] = None,
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    from .extendedAttribute import build_extension_elements

    if edge_index is None:
        edge_index = build_edge_index(root)

    results: List[dict] = []

    wf_processes = root.find(_xpdl("WorkflowProcesses"))
    if wf_processes is None:
        wf_processes = root.find("WorkflowProcesses")
    if wf_processes is None:
        return results

    for wp in wf_processes:
        if _local(wp.tag) != "WorkflowProcess":
            continue

        process_id = wp.attrib.get("Id", "") or wp.attrib.get("id", "")
        if called_process_ids and process_id in called_process_ids:
            continue

        trans_elem = wp.find(_xpdl("Transitions"))
        if trans_elem is None:
            trans_elem = wp.find("Transitions")
        if trans_elem is None:
            continue

        for tr in trans_elem:
            if _local(tr.tag) != "Transition":
                continue

            tr_id   = tr.attrib.get("Id", "") or tr.attrib.get("id", "")
            tr_name = tr.attrib.get("Name", "") or None
            fr      = tr.attrib.get("From", "")
            to      = tr.attrib.get("To", "")

            doc_elem = tr.find(_xpdl("Description")) or tr.find("Description")
            documentation = doc_elem.text.strip() if (doc_elem is not None and doc_elem.text) else None

            ext = build_extension_elements(tr, definitions)

            edge_data = edge_index.get(tr_id, {})
            waypoints = [{"x": wp_pt["x"], "y": wp_pt["y"]}
                         for wp_pt in edge_data.get("waypoints", [])]
            bounds    = edge_data.get("bounds")

            lane_id = None
            if lanes:
                lane_id = find_lane_for_connector(waypoints, lanes)

            results.append({
                "id":      tr_id,
                "name":    tr_name,
                "type":    "sequenceFlow",
                "subType": "none",
                "incoming": [fr] if fr else [],
                "outgoing": [to] if to else [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"waypoints": waypoints, "bounds": bounds},
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           tr_name,
                }
            })

    return results


def parse_associations(
    root: ET.Element,
    definitions: Dict[str, dict],
    edge_index: Optional[Dict[str, dict]] = None,
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse <Associations><Association Source Target> dari level Package.
    XPDL menyimpan Association di Package level (bukan di WorkflowProcess).
    """
    from .extendedAttribute import build_extension_elements

    if edge_index is None:
        edge_index = build_edge_index(root)

    results: List[dict] = []

    assoc_elem = root.find(_xpdl("Associations"))
    if assoc_elem is None:
        assoc_elem = root.find("Associations")
    if assoc_elem is None:
        return results

    for assoc in assoc_elem:
        if _local(assoc.tag) != "Association":
            continue

        assoc_id = assoc.attrib.get("Id", "") or assoc.attrib.get("id", "")
        source   = assoc.attrib.get("Source", "")
        target   = assoc.attrib.get("Target", "")

        ext = build_extension_elements(assoc, definitions)

        edge_data = edge_index.get(assoc_id, {})
        waypoints = [{"x": wp_pt["x"], "y": wp_pt["y"]}
                     for wp_pt in edge_data.get("waypoints", [])]
        bounds    = edge_data.get("bounds")

        lane_id = None
        if lanes:
            lane_id = find_lane_for_connector(waypoints, lanes)

        results.append({
            "id":      assoc_id,
            "name":    None,
            "type":    "association",
            "subType": "none",
            "incoming": [source] if source else [],
            "outgoing": [target] if target else [],
            "documentation": None,
            "extensionElements": ext,
            "position": {"waypoints": waypoints, "bounds": bounds},
            "properties": {
                "pool_processRef": None,
                "lane_id":         lane_id,
                "label":           None,
            }
        })

    return results


def parse_message_flows(
    root: ET.Element,
    definitions: Dict[str, dict],
    edge_index: Optional[Dict[str, dict]] = None,
) -> List[dict]:
    """
    Parse <MessageFlows><MessageFlow> dari level Package XPDL.
    Source dan Target adalah Pool ID, bukan Activity ID.
    """
    from .extendedAttribute import build_extension_elements

    if edge_index is None:
        edge_index = build_edge_index(root)

    results: List[dict] = []

    mf_elem = root.find(_xpdl("MessageFlows"))
    if mf_elem is None:
        mf_elem = root.find("MessageFlows")
    if mf_elem is None:
        return results

    for mf in mf_elem:
        if _local(mf.tag) != "MessageFlow":
            continue

        mf_id  = mf.attrib.get("Id", "") or mf.attrib.get("id", "")
        source = mf.attrib.get("Source", "")
        target = mf.attrib.get("Target", "")

        ext = build_extension_elements(mf, definitions)

        edge_data = edge_index.get(mf_id, {})
        waypoints = [{"x": wp_pt["x"], "y": wp_pt["y"]}
                     for wp_pt in edge_data.get("waypoints", [])]
        bounds    = edge_data.get("bounds")

        results.append({
            "id":      mf_id,
            "name":    None,
            "type":    "messageFlow",
            "subType": "none",
            "incoming": [source] if source else [],
            "outgoing": [target] if target else [],
            "documentation": None,
            "extensionElements": ext,
            "position": {"waypoints": waypoints, "bounds": bounds},
            "properties": {
                "pool_processRef": None,
                "lane_id":         None,
                "label":           None,
            }
        })

    return results


def parse_connectors(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> dict:
    edge_index = build_edge_index(root)
    return {
        "sequenceFlows": parse_sequence_flows(
            root, definitions, edge_index, lanes, shape_index, called_process_ids
        ),
        "association": parse_associations(
            root, definitions, edge_index, lanes, shape_index, called_process_ids
        ),
        "messageFlows": parse_message_flows(root, definitions, edge_index),
    }