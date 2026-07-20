import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

# ─── Namespace ───────────────────────────────────────────────
_NS_BPMN = "http://www.omg.org/spec/BPMN/20100524/MODEL"
_NS_DI   = "http://www.omg.org/spec/BPMN/20100524/DI"
_NS_DC   = "http://www.omg.org/spec/DD/20100524/DC"

def _bpmn(tag: str) -> str:
    return "{%s}%s" % (_NS_BPMN, tag)

def _di(tag: str) -> str:
    return "{%s}%s" % (_NS_DI, tag)

def _dc(tag: str) -> str:
    return "{%s}%s" % (_NS_DC, tag)


# ─── Import helpers ──────────────────────────────────────────
from .helper import build_edge_index, find_lane_for_object, find_lane_for_connector


# ─────────────────────────────────────────────────────────────
# HELPER: ambil BPMNLabel bounds untuk label connector
# ─────────────────────────────────────────────────────────────

def _get_edge_label(root: ET.Element, elem_id: str) -> Optional[str]:
    """
    Ambil teks label dari BPMNLabel > Bounds yang ada di BPMNEdge
    terkait elemen tersebut. Jika tidak ada, return None.
    
    Catatan: Bizagi menyimpan label connector di BPMNLabel, bukan sebagai
    atribut name di XML edges tersebut.
    """
    for edge in root.iter(_di("BPMNEdge")):
        if edge.attrib.get("bpmnElement") == elem_id:
            label = edge.find(_di("BPMNLabel"))
            if label is not None:
                # Bounds label ada, tapi text-nya ada di atribut 'name' elemen BPMN itu sendiri
                return None  # label text diambil dari atribut name elemen
    return None


# ─────────────────────────────────────────────────────────────
# HELPER: cari processRef dari source/target element
# ─────────────────────────────────────────────────────────────

def _find_process_ref_for_element(elem_id: str, root: ET.Element) -> Optional[str]:
    """
    Cari process id yang mengandung elemen dengan id tertentu.
    Returns process.attrib['id'] (= processRef dari participant).
    """
    for process in root.findall(_bpmn("process")):
        # Cari di semua child element dalam process ini
        for child in process.iter():
            if child.attrib.get("id") == elem_id:
                return process.attrib.get("id")
    return None


# ─────────────────────────────────────────────────────────────
# BAGIAN 1 – PARSE SEQUENCE FLOWS
# ─────────────────────────────────────────────────────────────

def parse_sequence_flows(
    root: ET.Element,
    definitions: Dict[str, dict],
    edge_index: Optional[Dict[str, list]] = None,
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse semua <sequenceFlow> dari seluruh <process>.

    Schema output setiap item:
    {
        "id": str,
        "name": str,
        "type": "sequenceFlow",
        "subType": "none",
        "incoming": [sourceRef],
        "outgoing": [targetRef],
        "documentation": str,
        "extensionElements": {...},
        "position": {"waypoints": [{"x": float, "y": float}, ...]},
        "properties": {
            "pool_processRef": str,   <- process id yang mengandung sequenceFlow
            "lane_id": str | None,    <- lane dari source element
            "label": str | None       <- nama dari atribut name
        }
    }

    Notes
    -----
    - sequenceFlow ada di dalam <process>, sehingga pool_processRef = process.id
    - lane_id dicari dari posisi sourceRef element (karena SF bisa lintas lane)
    """
    from .extendedAttribute import build_extension_elements

    if edge_index is None:
        edge_index = build_edge_index(root)

    results: List[dict] = []

    for process in root.findall(_bpmn("process")):
        process_id = process.attrib.get("id", "")
        if called_process_ids and process_id in called_process_ids:
            continue

        for sf in process.findall(_bpmn("sequenceFlow")):
            sf_id      = sf.attrib.get("id", "")
            sf_name    = sf.attrib.get("name", "") or None
            source_ref = sf.attrib.get("sourceRef", "")
            target_ref = sf.attrib.get("targetRef", "")

            # documentation
            doc_elem = sf.find(_bpmn("documentation"))
            documentation = None
            if doc_elem is not None and doc_elem.text:
                documentation = doc_elem.text.strip()

            # extensionElements
            ext = build_extension_elements(sf, definitions)

            # waypoints dan bounds dari edge_index
            edge_data = edge_index.get(sf_id, {})
            waypoints = [
                {"x": wp["x"], "y": wp["y"]}
                for wp in edge_data.get("waypoints", [])
            ]
            bounds = edge_data.get("bounds")  # None jika tidak ada label

            # lane_id: gunakan waypoints (x,y) karena connector tidak punya width/height
            lane_id = None
            if lanes:
                lane_id = find_lane_for_connector(waypoints, lanes)

            results.append({
                "id":      sf_id,
                "name":    sf_name,
                "type":    "sequenceFlow",
                "subType": "none",
                "incoming": [source_ref] if source_ref else [],
                "outgoing": [target_ref] if target_ref else [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": {
                    "waypoints": waypoints,
                    "bounds":    bounds,
                },
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           sf_name,
                }
            })

    return results


# ─────────────────────────────────────────────────────────────
# BAGIAN 2 – PARSE ASSOCIATIONS
# ─────────────────────────────────────────────────────────────

def parse_associations(
    root: ET.Element,
    definitions: Dict[str, dict],
    edge_index: Optional[Dict[str, list]] = None,
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse semua <association> dari seluruh <process>.

    Schema output setiap item:
    {
        "id": str,
        "name": None,             <- association tidak punya name
        "type": "association",
        "subType": "none",
        "incoming": [sourceRef],
        "outgoing": [targetRef],
        "documentation": str,
        "extensionElements": {...},
        "position": {"waypoints": [...]},
        "properties": {
            "pool_processRef": str | None,
            "lane_id": str | None,
            "label": None
        }
    }

    Notes
    -----
    - association bisa cross-pool, sehingga pool_processRef mungkin None
      (jika sourceRef tidak ditemukan di process manapun, itu antar pool).
    - lane_id dicari dari posisi sourceRef.
    """
    from .extendedAttribute import build_extension_elements

    if edge_index is None:
        edge_index = build_edge_index(root)

    results: List[dict] = []

    for process in root.findall(_bpmn("process")):
        process_id = process.attrib.get("id", "")
        if called_process_ids and process_id in called_process_ids:
            continue

        for assoc in process.findall(_bpmn("association")):
            assoc_id   = assoc.attrib.get("id", "")
            source_ref = assoc.attrib.get("sourceRef", "")
            target_ref = assoc.attrib.get("targetRef", "")

            # documentation (association kadang tidak punya documentation)
            doc_elem = assoc.find(_bpmn("documentation"))
            documentation = None
            if doc_elem is not None and doc_elem.text:
                documentation = doc_elem.text.strip()

            # extensionElements
            ext = build_extension_elements(assoc, definitions)

            # waypoints dan bounds dari edge_index
            edge_data = edge_index.get(assoc_id, {})
            waypoints = [
                {"x": wp["x"], "y": wp["y"]}
                for wp in edge_data.get("waypoints", [])
            ]
            bounds = edge_data.get("bounds")

            # lane_id: gunakan waypoints (x,y)
            lane_id = None
            if lanes:
                lane_id = find_lane_for_connector(waypoints, lanes)

            results.append({
                "id":      assoc_id,
                "name":    None,
                "type":    "association",
                "subType": "none",
                "incoming": [source_ref] if source_ref else [],
                "outgoing": [target_ref] if target_ref else [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": {
                    "waypoints": waypoints,
                    "bounds":    bounds,
                },
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           None,
                }
            })

    return results


# ─────────────────────────────────────────────────────────────
# BAGIAN 3 – PARSE MESSAGE FLOWS
# ─────────────────────────────────────────────────────────────

def parse_message_flows(
    root: ET.Element,
    definitions: Dict[str, dict],
    edge_index: Optional[Dict[str, list]] = None
) -> List[dict]:
    """
    Parse semua <messageFlow> dari <collaboration>.

    Schema output setiap item:
    {
        "id": str,
        "name": str,
        "type": "messageFlow",
        "subType": "none",
        "incoming": [sourceRef],
        "outgoing": [targetRef],
        "documentation": str,
        "extensionElements": {...},   <- selalu kosong (anomali Bizagi)
        "position": {"waypoints": [...]},
        "properties": {
            "pool_processRef": None,  <- messageFlow cross-pool, jadi None
            "lane_id": None,
            "label": str | None
        }
    }

    Notes
    -----
    - messageFlow HANYA ada di <collaboration>, bukan di <process>.
    - Bizagi bug: messageFlow bisa punya ExtendedAttributeDefinition tapi
      tidak ada ExtendedAttributeValues → extensionElements selalu kosong.
    - pool_processRef = None karena mengHubungkan ANTAR pool.
    """
    if edge_index is None:
        edge_index = build_edge_index(root)

    results: List[dict] = []

    collab = root.find(_bpmn("collaboration"))
    if collab is None:
        return results

    for mf in collab.findall(_bpmn("messageFlow")):
        mf_id      = mf.attrib.get("id", "")
        mf_name    = mf.attrib.get("name", "") or None
        source_ref = mf.attrib.get("sourceRef", "")
        target_ref = mf.attrib.get("targetRef", "")

        # documentation
        doc_elem = mf.find(_bpmn("documentation"))
        documentation = None
        if doc_elem is not None and doc_elem.text:
            documentation = doc_elem.text.strip()

        # extensionElements — karena anomali Bizagi, tidak ada Values
        # Tetap kosong agar konsisten
        ext = {
            "extendedAttributeDefinition": [],
            "extendedAttributeValues":     []
        }

        # waypoints dan bounds dari edge_index
        edge_data = edge_index.get(mf_id, {})
        waypoints = [
            {"x": wp["x"], "y": wp["y"]}
            for wp in edge_data.get("waypoints", [])
        ]
        bounds = edge_data.get("bounds")

        results.append({
            "id":      mf_id,
            "name":    mf_name,
            "type":    "messageFlow",
            "subType": "none",
            "incoming": [source_ref] if source_ref else [],
            "outgoing": [target_ref] if target_ref else [],
            "documentation": documentation,
            "extensionElements": ext,
            "position": {
                "waypoints": waypoints,
                "bounds":    bounds,
            },
            "properties": {
                "pool_processRef": None,
                "lane_id":         None,
                "label":           mf_name,
            }
        })

    return results


# ─────────────────────────────────────────────────────────────
# BAGIAN 4 – ENTRY POINT utama
# ─────────────────────────────────────────────────────────────

def parse_connectors(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> dict:
    """
    Entry point untuk parsing keseluruhan bagian Connector.
    """
    edge_index = build_edge_index(root)

    return {
        "sequenceFlows": parse_sequence_flows(
            root, definitions, edge_index, lanes, shape_index, called_process_ids
        ),
        "association": parse_associations(
            root, definitions, edge_index, lanes, shape_index, called_process_ids
        ),
        "messageFlows": parse_message_flows(
            root, definitions, edge_index
        ),
    }