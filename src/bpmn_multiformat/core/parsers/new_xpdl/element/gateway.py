"""
gateway.py  (new_xpdl)
======================
Parser untuk Gateway XPDL (Bizagi).

Struktur XPDL:
  <Activity>
    <Route [GatewayType="..."] [GatewayDirection="..."] [MarkerVisible="true|false"] />
  </Activity>

Pemetaan GatewayType → subType:
  (kosong / tidak ada)  → "exclusiveGateway"  (default Bizagi = XOR)
  "Parallel"            → "parallelGateway"
  "Inclusive"           → "inclusiveGateway"
  "Complex"             → "complexGateway"
  "EventBased"          → "eventBasedGateway"

MarkerVisible:
  Pada exclusiveGateway Bizagi:
    MarkerVisible="true"  → XOR dengan tanda X (tetap exclusiveGateway)
    MarkerVisible="false" → XOR tanpa tanda   (tetap exclusiveGateway)
  Ini tidak mengubah subType, hanya visual representation.

GatewayDirection:
  "Diverging" / "Converging" — ini juga hanya informasi tambahan,
  tidak mengubah jenis gateway (sesuai dengan BPMN output schema).
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Set

_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


_GATEWAY_TYPE_MAP = {
    "":          "exclusiveGateway",
    "parallel":  "parallelGateway",
    "inclusive": "inclusiveGateway",
    "complex":   "complexGateway",
    "eventbased": "eventBasedGateway",
}


def _resolve_gateway_subtype(route_elem: ET.Element):
    """
    Tentukan subType gateway dari atribut <Route GatewayType>.
    Mengembalikan string untuk semua tipe (tidak ada dict khusus seperti BPMN
    untuk eventBasedGateway, karena Bizagi XPDL tidak menyimpan instantiate/eventGatewayType).
    """
    gtype = route_elem.attrib.get("GatewayType", "").strip().lower()
    return _GATEWAY_TYPE_MAP.get(gtype, "exclusiveGateway")


def _build_transition_index(process_elem: ET.Element) -> Dict[str, Dict[str, List[str]]]:
    idx: Dict[str, Dict[str, List[str]]] = {}

    def _ensure(aid: str):
        if aid not in idx:
            idx[aid] = {"incoming": [], "outgoing": []}

    trans_elem = process_elem.find(_xpdl("Transitions"))
    if trans_elem is None:
        trans_elem = process_elem.find("Transitions")
    if trans_elem is None:
        return idx

    for tr in trans_elem:
        if _local(tr.tag) != "Transition":
            continue
        tr_id = tr.attrib.get("Id", "") or tr.attrib.get("id", "")
        fr    = tr.attrib.get("From", "")
        to    = tr.attrib.get("To", "")
        if fr:
            _ensure(fr)
            if tr_id not in idx[fr]["outgoing"]:
                idx[fr]["outgoing"].append(tr_id)
        if to:
            _ensure(to)
            if tr_id not in idx[to]["incoming"]:
                idx[to]["incoming"].append(tr_id)

    return idx


def parse_gateways(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None
) -> List[dict]:
    """
    Parse semua Gateway dari <WorkflowProcess><Activities><Activity><Route>.

    Hanya top-level activities (bukan dari ActivitySet).
    """
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

    results: List[dict] = []
    seen_ids: Set[str] = set()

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

        tr_idx = _build_transition_index(wp)

        activities_elem = wp.find(_xpdl("Activities"))
        if activities_elem is None:
            activities_elem = wp.find("Activities")
        if activities_elem is None:
            continue

        for act in activities_elem:
            if _local(act.tag) != "Activity":
                continue

            # Cek <Route>
            route_elem = act.find(_xpdl("Route"))
            if route_elem is None:
                route_elem = act.find("Route")
            if route_elem is None:
                continue

            act_id   = act.attrib.get("Id", "") or act.attrib.get("id", "")
            act_name = act.attrib.get("Name", "") or None

            if not act_id or act_id in seen_ids:
                continue
            seen_ids.add(act_id)

            sub_type = _resolve_gateway_subtype(route_elem)

            tr_info  = tr_idx.get(act_id, {})
            incoming = tr_info.get("incoming", [])
            outgoing = tr_info.get("outgoing", [])

            doc_elem = act.find(_xpdl("Documentation"))
            if doc_elem is None:
                doc_elem = act.find("Documentation")
            documentation = doc_elem.text.strip() if (doc_elem is not None and doc_elem.text) else None

            ext = build_extension_elements(act, definitions)

            bounds = None
            if shape_index:
                entry = shape_index.get(act_id)
                if entry:
                    bounds = entry.get("bounds")

            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(act_id, shape_index, lanes)

            results.append({
                "id":      act_id,
                "name":    act_name,
                "type":    "gateway",
                "subType": sub_type,
                "incoming": incoming,
                "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           act_name,
                }
            })

    return results


def parse_gateways_all(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[Set[str]] = None
) -> dict:
    return {
        "gateway": parse_gateways(
            root, definitions, lanes, shape_index, called_process_ids
        )
    }
