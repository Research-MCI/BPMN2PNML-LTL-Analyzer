"""
subprocess.py
=============
Parser untuk semua varian SubProcess BPMN.

Logika type & subType
---------------------
- type   : selalu "subProcess" (tetap)
- subType: ditentukan dari tag XML:

  Tag XML                          subType
  ───────────────────────────────  ─────────────────
  callActivity                  →  callActivity
  subProcess (normal)           →  subProcess
  subProcess + triggeredByEvent →  eventSubProcess
  transaction                   →  transaction
  adHocSubProcess               →  adHocSubProcess

boundaryEvent
-------------
- Parsed berdasarkan attachedToRef = subprocess id
- subType = child *EventDefinition tag (mirip intermediateEvent)

hierarchy
---------
- Non-nested (subProcess / eventSubProcess / transaction / adHocSubProcess):
  → hierarchy diisi dari child elements yang ada di dalam tag itu sendiri
  → format: { metadata: null, flowObjects: {...}, Artifacts: {...},
               Connector: {...}, Swimlanes: null }

- callActivity (nested):
  → hierarchy = null untuk saat ini (menunggu implementasi file eksternal)

- subProcess/transaction/adHocSubProcess KOSONG (tanpa child elements):
  → hierarchy tetap terstruktur penuh, tapi semua list = []
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

_NS_BPMN = "http://www.omg.org/spec/BPMN/20100524/MODEL"


def _bpmn(tag: str) -> str:
    return "{%s}%s" % (_NS_BPMN, tag)


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


# ─────────────────────────────────────────────────────────────
# Tag XML yang dianggap sebagai SubProcess (lowercase)
# ─────────────────────────────────────────────────────────────

_SUBPROCESS_TAGS = {
    "subprocess",
    "callactivity",
    "transaction",
    "adhocsubprocess",
}

# Tag yang termasuk inline (non-nested) — punya child elements di XML yg sama
_INLINE_SUBPROCESS_TAGS = {
    "subprocess",
    "transaction",
    "adhocsubprocess",
}

# Tag Event definitions (untuk boundaryEvent subType)
_EVENT_DEF_SUFFIX = "EventDefinition"


# ─────────────────────────────────────────────────────────────
# HELPER: resolve subType subprocess
# ─────────────────────────────────────────────────────────────

def _resolve_subprocess_subtype(elem: ET.Element) -> str:
    local = _local(elem.tag)
    local_lower = local.lower()

    if local_lower == "callactivity":
        return "callActivity"
    elif local_lower == "transaction":
        return "transactionSubProcess"
    elif local_lower == "adhocsubprocess":
        return "adHocSubProcess"
    elif local_lower == "subprocess":
        if elem.attrib.get("triggeredByEvent", "").lower() == "true":
            return "eventSubProcess"
        return "subProcess"

    return local


# ─────────────────────────────────────────────────────────────
# HELPER: resolve subType boundaryEvent
# ─────────────────────────────────────────────────────────────

def _resolve_boundary_subtype(elem: ET.Element) -> str:
    defs = [c for c in elem if _local(c.tag).endswith(_EVENT_DEF_SUFFIX)]
    count = len(defs)

    if count == 0:
        return "none"
    elif count == 1:
        return _local(defs[0].tag)
    else:
        if elem.attrib.get("parallelMultiple", "").lower() == "true":
            return "parallelMultipleEventDefinition"
        return "multipleEventDefinition"


# ─────────────────────────────────────────────────────────────
# HELPER: parse boundaryEvent attached ke subprocess
# ─────────────────────────────────────────────────────────────

def _parse_boundary_events(
    process_elem: ET.Element,
    sp_id: str,
    definitions: Dict[str, dict],
    shape_index: Optional[Dict[str, dict]] = None
) -> List[dict]:
    from .extendedAttribute import build_extension_elements

    results: List[dict] = []
    for be in process_elem.findall(_bpmn("boundaryEvent")):
        if be.attrib.get("attachedToRef") != sp_id:
            continue

        be_id   = be.attrib.get("id", "")
        be_name = be.attrib.get("name", "") or None
        sub_type = _resolve_boundary_subtype(be)

        outgoing = [
            e.text.strip()
            for e in be.findall(_bpmn("outgoing"))
            if e.text and e.text.strip()
        ]

        ext = build_extension_elements(be, definitions)

        bounds = None
        if shape_index:
            entry = shape_index.get(be_id)
            if entry:
                bounds = entry.get("bounds")

        results.append({
            "id":      be_id,
            "name":    be_name,
            "type":    "boundaryEvent",
            "subType": sub_type,
            "outgoing": outgoing,
            "extensionElements": ext,
            "position": {"bounds": bounds},
        })

    return results


# ─────────────────────────────────────────────────────────────
# HIERARCHY BUILDER: Non-Nested (inline child elements)
# ─────────────────────────────────────────────────────────────

def _build_inline_hierarchy(
    sp_elem: ET.Element,
    definitions: Dict[str, dict],
    shape_index: Optional[Dict[str, dict]] = None
) -> dict:
    """
    Parse konten dari elemen inline (subProcess / transaction / adHocSubProcess).

    Konten adalah child element langsung dari sp_elem.
    Returns dict sesuai format hierarchy pada output_standart.json:
    {
        "metadata": null,
        "flowObjects": {
            "startevent": [...],
            "endevent": [...],
            "intermediateevent": [...],
            "gateway": [...],
            "task": [...],
            "subprocess": [...]
        },
        "artifacts": {
            "dataObject": [...],
            "dataStore": [...],
            "annotation": [...]
        },
        "connector": {
            "sequenceFlows": [...],
            "association": [],
            "messageFlows": []
        },
        "swimlanes": null
    }
    """
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

    # ── Tag sets untuk klasifikasi ─────────────────────────────
    _start_tags     = {"startevent"}
    _end_tags       = {"endevent"}
    _throw_tags     = {"intermediatethrowevent"}
    _catch_tags     = {"intermediatecatchevent"}
    _gateway_tags   = {"parallelgateway","exclusivegateway","inclusivegateway",
                       "complexgateway","eventbasedgateway"}
    _task_tags      = {"task","usertask","servicetask","manualtask","businessruletask",
                       "scripttask","sendtask","receivetask","monitoringtask",
                       "globalusertask","globalscripttask","globalmanualchoreographytask"}
    _sp_tags        = {"subprocess","callactivity","transaction","adhocsubprocess"}
    _sf_tags        = {"sequenceflow"}
    _assoc_tags     = {"association"}
    _do_tags        = {"dataobject"}
    _ds_tags        = {"datastorereference"}
    _ta_tags        = {"textannotation"}

    startevent      = []
    endevent        = []
    intermediateevent = []
    gateway         = []
    task            = []
    subprocess_list = []
    seq_flows       = []
    associations    = []
    data_objects    = []
    data_stores     = []
    annotations     = []

    # Proses setiap child langsung dari sp_elem
    for child in sp_elem:
        loc = _local(child.tag).lower()
        cid   = child.attrib.get("id", "")
        cname = child.attrib.get("name", "") or None

        # Ambil bounds dari shape_index
        bounds = None
        if shape_index and cid:
            entry = shape_index.get(cid)
            if entry:
                bounds = entry.get("bounds")

        # Ambil extensionElements
        ext = build_extension_elements(child, definitions)

        # incoming / outgoing
        incoming = [e.text.strip() for e in child.findall(_bpmn("incoming")) if e.text and e.text.strip()]
        outgoing = [e.text.strip() for e in child.findall(_bpmn("outgoing")) if e.text and e.text.strip()]

        # documentation
        doc_el = child.find(_bpmn("documentation"))
        documentation = doc_el.text.strip() if (doc_el is not None and doc_el.text) else None

        # ── START EVENT ───────────────────────────────────────
        if loc in _start_tags:
            defs_ev = [c for c in child if _local(c.tag).endswith("EventDefinition")]
            n_defs = len(defs_ev)
            if n_defs == 0:
                sub_type = "none"
            elif n_defs == 1:
                sub_type = _local(defs_ev[0].tag)
            else:
                sub_type = "parallelMultipleEventDefinition" if child.attrib.get("parallelMultiple","").lower()=="true" else "multipleEventDefinition"

            startevent.append({
                "id": cid, "name": cname,
                "type": "startEvent", "subType": sub_type,
                "incoming": [], "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {"pool_processRef": None, "lane_id": None, "label": cname}
            })

        # ── END EVENT ─────────────────────────────────────────
        elif loc in _end_tags:
            defs_ev = [c for c in child if _local(c.tag).endswith("EventDefinition")]
            n_defs = len(defs_ev)
            if n_defs == 0:
                sub_type = "none"
            elif n_defs == 1:
                sub_type = _local(defs_ev[0].tag)
            else:
                sub_type = "parallelMultipleEventDefinition" if child.attrib.get("parallelMultiple","").lower()=="true" else "multipleEventDefinition"

            endevent.append({
                "id": cid, "name": cname,
                "type": "endEvent", "subType": sub_type,
                "incoming": incoming, "outgoing": [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {"pool_processRef": None, "lane_id": None, "label": cname}
            })

        # ── INTERMEDIATE THROW ────────────────────────────────
        elif loc in _throw_tags:
            defs_ev = [c for c in child if _local(c.tag).endswith("EventDefinition")]
            sub_type = _local(defs_ev[0].tag) if len(defs_ev)==1 else ("multipleEventDefinition" if defs_ev else "none")
            intermediateevent.append({
                "id": cid, "name": cname,
                "type": "intermediateThrowEvent", "subType": sub_type,
                "incoming": incoming, "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {"pool_processRef": None, "lane_id": None, "label": cname}
            })

        # ── INTERMEDIATE CATCH ────────────────────────────────
        elif loc in _catch_tags:
            defs_ev = [c for c in child if _local(c.tag).endswith("EventDefinition")]
            sub_type = _local(defs_ev[0].tag) if len(defs_ev)==1 else ("multipleEventDefinition" if defs_ev else "none")
            intermediateevent.append({
                "id": cid, "name": cname,
                "type": "intermediateCatchEvent", "subType": sub_type,
                "incoming": incoming, "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {"pool_processRef": None, "lane_id": None, "label": cname}
            })

        # ── GATEWAY ───────────────────────────────────────────
        elif loc in _gateway_tags:
            local_orig = _local(child.tag)
            if loc == "eventbasedgateway":
                instantiate  = child.attrib.get("instantiate", "false").lower()
                gateway_type = child.attrib.get("eventGatewayType", "Exclusive")
                sub_type = {
                    "eventBasedGateway": {
                        "instantiate": instantiate,
                        "eventGatewayType": gateway_type
                    }
                }
            else:
                sub_type = local_orig

            gateway.append({
                "id": cid, "name": cname,
                "type": "gateway", "subType": sub_type,
                "incoming": incoming, "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {"pool_processRef": None, "lane_id": None, "label": cname}
            })

        # ── TASK ──────────────────────────────────────────────
        elif loc in _task_tags:
            local_orig = _local(child.tag)
            sub_type = local_orig if loc != "task" else "task"
            task.append({
                "id": cid, "name": cname,
                "type": "task", "subType": sub_type,
                "incoming": incoming, "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {"pool_processRef": None, "lane_id": None, "label": cname}
            })

        # ── NESTED SUBPROCESS (recursive) ────────────────────
        elif loc in _sp_tags:
            child_sub_type = _resolve_subprocess_subtype(child)
            # Jika inline (bukan callActivity), parse recursively
            child_called_el = None
            child_hierarchy = None
            if loc in _INLINE_SUBPROCESS_TAGS:
                child_hierarchy = _build_inline_hierarchy(child, definitions, shape_index)
            else:
                # callActivity: ambil calledElement dari atribut XML (bisa kosong/null)
                raw_called = child.attrib.get("calledElement", "")
                child_called_el = raw_called if raw_called else None

            subprocess_list.append({
                "id": cid, "name": cname,
                "type": "subProcess", "subType": child_sub_type,
                "incoming": incoming, "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "calledElement": child_called_el,
                "hierarchy": child_hierarchy,
                "boundaryEvent": [],  # boundary di dalam hierarchy tidak punya boundaryEvent
                "position": {"bounds": bounds},
                "properties": {"pool_processRef": None, "lane_id": None, "label": cname}
            })

        # ── SEQUENCE FLOW ─────────────────────────────────────
        elif loc in _sf_tags:
            source = child.attrib.get("sourceRef", "")
            target = child.attrib.get("targetRef", "")
            sf_name = child.attrib.get("name", "") or None
            seq_flows.append({
                "id": cid, "name": sf_name,
                "type": "sequenceFlow", "subType": "none",
                "incoming": [source] if source else [],
                "outgoing": [target] if target else [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"waypoints": [], "bounds": None},
                "properties": {"pool_processRef": None, "lane_id": None, "label": sf_name}
            })

        # ── ASSOCIATION ───────────────────────────────────────
        elif loc in _assoc_tags:
            source = child.attrib.get("sourceRef", "")
            target = child.attrib.get("targetRef", "")
            associations.append({
                "id": cid, "name": None,
                "type": "association", "subType": "none",
                "incoming": [source] if source else [],
                "outgoing": [target] if target else [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"waypoints": [], "bounds": None},
                "properties": {"pool_processRef": None, "lane_id": None, "label": None}
            })

        # ── DATA OBJECT ──────────────────────────────────────
        elif loc in _do_tags:
            data_objects.append({
                "id": cid, "name": cname,
                "type": "dataObject", "subType": "none",
                "incoming": [], "outgoing": [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {"pool_processRef": None, "lane_id": None, "label": cname}
            })

        # ── DATA STORE REFERENCE ──────────────────────────────
        elif loc in _ds_tags:
            data_stores.append({
                "id": cid, "name": cname,
                "type": "dataStoreReference", "subType": "none",
                "incoming": [], "outgoing": [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {"pool_processRef": None, "lane_id": None, "label": cname}
            })

        # ── TEXT ANNOTATION ───────────────────────────────────
        elif loc in _ta_tags:
            text_el = child.find(_bpmn("text"))
            ta_name = text_el.text.strip() if (text_el is not None and text_el.text) else None
            annotations.append({
                "id": cid, "name": ta_name,
                "type": "textAnnotation", "subType": "none",
                "incoming": [], "outgoing": [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {"pool_processRef": None, "lane_id": None, "label": ta_name}
            })

    _result_tmp = {
        "flowObjects": {
            "startEvent":        startevent,
            "endEvent":          endevent,
            "intermediateEvent": intermediateevent,
            "gateway":           gateway,
            "task":              task,
            "subprocess":        subprocess_list,
        },
        "artifacts": {
            "dataObject":  data_objects,
            "dataStore":   data_stores,
            "annotation":  annotations,
        },
        "connector": {
            "sequenceFlows": seq_flows,
            "association":   associations,
            "messageFlows":  [],
        },
        "swimlanes": None,
    }

    from .helper import build_overview
    return {
        "metadata": None,
        "overview": build_overview(_result_tmp),
        "flowObjects": _result_tmp["flowObjects"],
        "artifacts": _result_tmp["artifacts"],
        "connector": _result_tmp["connector"],
        "swimlanes": _result_tmp["swimlanes"],
    }


# ─────────────────────────────────────────────────────────────
# HIERARCHY BUILDER: Same-file lookup (untuk callActivity Bonita)
# ─────────────────────────────────────────────────────────────

def _build_same_file_hierarchy(
    called_element: str,
    root: ET.Element,
    definitions: Dict[str, dict],
    shape_index: Optional[Dict[str, dict]] = None
) -> Optional[dict]:
    """
    Cari <process> di root yang sama dengan id atau name cocok
    dengan nilai calledElement dari callActivity.

    Digunakan untuk pola Bonita: beberapa <process> dalam 1 file .bpmn
    di mana satu process memanggil process lain via callActivity.

    Returns
    -------
    dict sesuai format hierarchy, atau None jika process tidak ditemukan.
    """
    for process in root.findall(_bpmn("process")):
        proc_id   = process.attrib.get("id", "")
        proc_name = process.attrib.get("name", "")

        if proc_id == called_element or proc_name == called_element:
            # tapi menggunakan elemen <process> bukan <subProcess>)
            return _build_inline_hierarchy(process, definitions, shape_index)

    return None


# ─────────────────────────────────────────────────────────────
# HIERARCHY BUILDER: External file lookup (untuk callActivity Bizagi)
# ─────────────────────────────────────────────────────────────

def _build_external_hierarchy(
    called_element: str,
    sibling_roots: List[ET.Element]
) -> Optional[dict]:
    """
    Cari process di file-file BPMN lain yang di-upload bersamaan (sibling_roots).
    Mencari kecocokan calledElement dengan process[@id] atau participant[@processRef].
    """
    for ext_root in sibling_roots:
        found = False
        # 1. Cek dari process ID
        for process in ext_root.findall(_bpmn("process")):
            if process.attrib.get("id") == called_element:
                found = True
                break
        
        # 2. Cek dari participant processRef (jika ada collaboration)
        if not found:
            collab = ext_root.find(_bpmn("collaboration"))
            if collab is not None:
                for part in collab.findall(_bpmn("participant")):
                    if part.attrib.get("processRef") == called_element:
                        found = True
                        break
        
        if found:
            # Import lokal untuk mencegah circular import
            from ..parser import parse_from_etree_internal
            # Sibling roots diteruskan kembali jika ada Nested Call Activity lebih dari 1 level
            return parse_from_etree_internal(ext_root, filename="external_call_activity.bpmn", sibling_roots=sibling_roots)

    return None


# ─────────────────────────────────────────────────────────────
# PARSE SUB PROCESSES
# ─────────────────────────────────────────────────────────────

def parse_subprocesses(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None,
    sibling_roots: Optional[List[ET.Element]] = None
) -> List[dict]:
    """
    Parse semua elemen SubProcess dari seluruh <process> di root.

    Menangani semua varian:
    - <callActivity>
    - <subProcess> (normal)
    - <subProcess triggeredByEvent="true">  → eventSubProcess
    - <transaction>
    - <adHocSubProcess>

    Hierarchy:
    - Non-callActivity → _build_inline_hierarchy() (child elements inline)
    - callActivity → null (menunggu implementasi external file)

    Parameters
    ----------
    root                : root element <definitions>
    definitions         : hasil parse_extended_attribute_definitions
    lanes               : list lane dict dari parse_lanes
    shape_index         : hasil build_shape_index
    external_bpmn_root  : root dari file BPMN eksternal untuk callActivity (TODO)
    """
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

    results: List[dict] = []
    seen_ids: set = set()

    # Bangun mapping element_id → process_id
    process_map: Dict[str, str] = {}
    for process in root.findall(_bpmn("process")):
        pid = process.attrib.get("id", "")
        for child in process.iter():
            cid = child.attrib.get("id")
            if cid and cid not in process_map:
                process_map[cid] = pid

    for process in root.findall(_bpmn("process")):
        process_id = process.attrib.get("id", "")

        # Hanya ambil direct children dari <process> (bukan rekursif)
        # karena nested subprocess akan ditangani oleh hierarchy
        for child in process:
            local = _local(child.tag).lower()
            if local not in _SUBPROCESS_TAGS:
                continue

            sp_id   = child.attrib.get("id", "")
            sp_name = child.attrib.get("name", "") or None

            if not sp_id or sp_id in seen_ids:
                continue
            seen_ids.add(sp_id)

            sub_type = _resolve_subprocess_subtype(child)

            # incoming / outgoing
            incoming = [
                e.text.strip()
                for e in child.findall(_bpmn("incoming"))
                if e.text and e.text.strip()
            ]
            outgoing = [
                e.text.strip()
                for e in child.findall(_bpmn("outgoing"))
                if e.text and e.text.strip()
            ]

            # documentation
            doc_elem = child.find(_bpmn("documentation"))
            documentation = None
            if doc_elem is not None and doc_elem.text:
                documentation = doc_elem.text.strip()

            # extensionElements
            ext = build_extension_elements(child, definitions)

            # position
            bounds = None
            if shape_index:
                entry = shape_index.get(sp_id)
                if entry:
                    bounds = entry.get("bounds")

            # pool & lane
            proc_ref = process_map.get(sp_id, process_id)
            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(sp_id, shape_index, lanes)

            # boundaryEvent attached ke subprocess ini
            boundary_events = _parse_boundary_events(
                process, sp_id, definitions, shape_index
            )

            if local in _INLINE_SUBPROCESS_TAGS:
                # Non-nested: parse child elements inline
                called_element = None  # subProcess inline tidak punya calledElement
                hierarchy = _build_inline_hierarchy(child, definitions, shape_index)
            else:
                # callActivity: cek apakah ada calledElement
                raw_called = child.attrib.get("calledElement", "")
                called_element = raw_called if raw_called else None
                if called_element:
                    # 1. Coba Bonita pattern (process ada di file yang sama)
                    hierarchy = _build_same_file_hierarchy(
                        called_element, root, definitions, shape_index
                    )
                    
                    # 2. Jika tidak ketemu di file yang sama, coba Bizagi pattern (di file eksternal)
                    if hierarchy is None and sibling_roots:
                        hierarchy = _build_external_hierarchy(called_element, sibling_roots)
                else:
                    # callActivity tanpa calledElement (bpmn.io, Camunda)
                    hierarchy = None

            results.append({
                "id":      sp_id,
                "name":    sp_name,
                "type":    "subProcess",
                "subType": sub_type,
                "incoming": incoming,
                "outgoing": outgoing,
                "documentation": documentation,
                "extensionElements": ext,
                "calledElement": called_element,
                "hierarchy": hierarchy,
                "boundaryEvent": boundary_events,
                "position": {"bounds": bounds},
                "properties": {
                    "pool_processRef": proc_ref or None,
                    "lane_id":         lane_id,
                    "label":           sp_name,
                }
            })

    return results


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_subprocesses_all(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None,
    sibling_roots: Optional[List[ET.Element]] = None
) -> dict:
    """
    Entry point wrapper.

    Returns
    -------
    dict
        {"subprocess": [...]}
    """
    return {
        "subprocess": parse_subprocesses(
            root, definitions, lanes, shape_index,
            called_process_ids=called_process_ids,
            sibling_roots=sibling_roots
        )
    }
