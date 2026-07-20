"""
artifacts.py
============
Parser untuk tiga jenis BPMN Artifact:
  - dataObject      → tag <dataObject>
  - datastore       → tag <dataStoreReference>
  - annotation      → tag <textAnnotation>

Bagian yang rumit: incoming / outgoing
--------------------------------------
Artifact TIDAK punya tag <incoming>/<outgoing> sendiri seperti task/event.
Hubungan data direpresentasikan melalui ioSpecification, dataInputAssociation,
dan dataOutputAssociation yang ADA DI DALAM element LAIN (task, subProcess,
startEvent yang bisa punya ioSpec).

Cara membaca keterhubungan ID:

  Task (parent element):
    <ioSpecification>
      <dataInput  id="INPUT_PORT_ID" />     ← port input task
      <dataOutput id="OUTPUT_PORT_ID" />    ← port output task
    </ioSpecification>
    <dataInputAssociation>                  ← data mengalir KE task
      <sourceRef>ARTIFACT_ID</sourceRef>   ← dari artifact/dataObject
      <targetRef>INPUT_PORT_ID</targetRef> ← ke port input task
    </dataInputAssociation>
    <dataOutputAssociation>                 ← data mengalir DARI task
      <sourceRef>OUTPUT_PORT_ID</sourceRef>← dari port output task
      <targetRef>ARTIFACT_ID</targetRef>   ← ke artifact/dataStore
    </dataOutputAssociation>

Interpretasi untuk artifact:
  - dataObject.outgoing = [task_id] di mana dataInputAssociation.sourceRef == dataObject.id
  - dataObject.incoming = [task_id] di mana dataOutputAssociation.targetRef == dataObject.id
  - dataStoreRef.incoming = [task_id] di mana dataOutputAssociation.targetRef == dataStoreRef.id
  - dataStoreRef.outgoing = [task_id] di mana dataInputAssociation.sourceRef == dataStoreRef.id
  - textAnnotation.incoming/outgoing = [] (tidak punya data association, hanya association biasa)
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple

# ─── Helpers ──────────────────────────────────────────────────

def _local(tag: str) -> str:
    """Ambil local name dari tag ElementTree (strip namespace)."""
    return tag.split("}")[-1] if "}" in tag else tag

_NS_BPMN = "http://www.omg.org/spec/BPMN/20100524/MODEL"

def _bpmn(tag: str) -> str:
    return "{%s}%s" % (_NS_BPMN, tag)


# ─────────────────────────────────────────────────────────────
# STEP 1: build_data_association_index
# Scan SELURUH dokumen untuk semua elemen yang punya
# ioSpecification + dataInputAssociation + dataOutputAssociation.
# Return: {artifact_id -> {"incoming": [parent_ids], "outgoing": [parent_ids]}}
# ─────────────────────────────────────────────────────────────

def build_data_association_index(root: ET.Element) -> Dict[str, dict]:
    """
    Bangun index keterhubungan data artifact dari seluruh proses.

    Scan semua element yang bisa punya ioSpecification:
      - task, subProcess, startEvent

    Untuk setiap parent element tersebut:
      1. Ambil semua dataInputAssociation  → artifact dikirim KE parent
         sourceRef = artifact_id  → artifact.outgoing += [parent_id]
      2. Ambil semua dataOutputAssociation → parent dikirim KE artifact
         targetRef = artifact_id  → artifact.incoming += [parent_id]

    Returns
    -------
    dict
        {artifact_id: {"incoming": [parent_id, ...], "outgoing": [parent_id, ...]}}

    Notes
    -----
    Tag yang bisa punya ioSpec + dataAssociation:
    task, subProcess, startEvent (per BPMN 2.0 spec dan pola Bizagi).
    """
    PARENT_TAGS = {"task", "usertask", "servicetask", "receivetask", "sendtask",
                   "scripttask", "manualtask", "businessruletask",
                   "subprocess", "startevent"}

    # index: artifact_id -> {"incoming": [], "outgoing": []}
    index: Dict[str, dict] = {}

    def _ensure(artifact_id: str):
        if artifact_id not in index:
            index[artifact_id] = {"incoming": [], "outgoing": []}

    # Hanya scan direct children dari setiap <process>
    # Element yang ada di dalam <subProcess> tidak diikutsertakan
    for process in root.findall(_bpmn("process")):
        for el in process:  # hanya direct children
            loc = _local(el.tag)
            if loc.lower() not in {t.lower() for t in PARENT_TAGS}:
                continue

            parent_id = el.attrib.get("id", "")
            if not parent_id:
                continue

            # dataInputAssociation: artifact → parent  (artifact.outgoing += parent)
            for dia in el.findall(_bpmn("dataInputAssociation")):
                src = dia.find(_bpmn("sourceRef"))
                if src is not None and src.text:
                    artifact_id = src.text.strip()
                    _ensure(artifact_id)
                    if parent_id not in index[artifact_id]["outgoing"]:
                        index[artifact_id]["outgoing"].append(parent_id)

            # dataOutputAssociation: parent → artifact  (artifact.incoming += parent)
            for doa in el.findall(_bpmn("dataOutputAssociation")):
                tgt = doa.find(_bpmn("targetRef"))
                if tgt is not None and tgt.text:
                    artifact_id = tgt.text.strip()
                    _ensure(artifact_id)
                    if parent_id not in index[artifact_id]["incoming"]:
                        index[artifact_id]["incoming"].append(parent_id)

    return index


# ─────────────────────────────────────────────────────────────
# HELPER: ambil process_id dari suatu elemen
# ─────────────────────────────────────────────────────────────

def _find_process_for_element(elem_id: str, root: ET.Element) -> Optional[str]:
    """Cari process.id yang memuat element dengan id tertentu."""
    for process in root.findall(_bpmn("process")):
        for child in process.iter():
            if child.attrib.get("id") == elem_id:
                return process.attrib.get("id")
    return None


# ─────────────────────────────────────────────────────────────
# HELPER: ambil shape bounds dari shape_index
# ─────────────────────────────────────────────────────────────

def _get_bounds(elem_id: str, shape_index: Optional[Dict[str, dict]]) -> Optional[dict]:
    """Ambil bounds dari shape_index jika tersedia."""
    if shape_index is None:
        return None
    entry = shape_index.get(elem_id)
    if entry is None:
        return None
    return entry.get("bounds")


# ─────────────────────────────────────────────────────────────
# BAGIAN 1: PARSE DATA OBJECTS
# ─────────────────────────────────────────────────────────────

def parse_data_objects(
    root: ET.Element,
    definitions: Dict[str, dict],
    data_assoc_index: Optional[Dict[str, dict]] = None,
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse semua <dataObject> dari seluruh <process>.

    Schema output setiap item:
    {
        "id": str,
        "name": str,
        "type": "dataObject",
        "subType": "none",
        "incoming": [task_id, ...],   ← dari dataOutputAssociation.targetRef == self.id
        "outgoing": [task_id, ...],   ← dari dataInputAssociation.sourceRef == self.id
        "documentation": str,
        "extensionElements": {...},
        "position": {"bounds": {"x", "y", "width", "height"}},
        "properties": {
            "pool_processRef": str,
            "lane_id": str | None,
            "label": str | None
        }
    }
    """
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

    if data_assoc_index is None:
        data_assoc_index = build_data_association_index(root)

    results: List[dict] = []

    for process in root.findall(_bpmn("process")):
        process_id = process.attrib.get("id", "")
        if called_process_ids and process_id in called_process_ids:
            continue

        for do in process.findall(_bpmn("dataObject")):
            do_id   = do.attrib.get("id", "")
            do_name = do.attrib.get("name", "") or None

            # documentation
            doc_elem = do.find(_bpmn("documentation"))
            documentation = None
            if doc_elem is not None and doc_elem.text:
                documentation = doc_elem.text.strip()

            # extensionElements
            ext = build_extension_elements(do, definitions)

            # incoming / outgoing dari data association index
            assoc = data_assoc_index.get(do_id, {"incoming": [], "outgoing": []})

            # position (bounds dari shape_index)
            bounds = _get_bounds(do_id, shape_index)
            position = {"bounds": bounds} if bounds else {"bounds": None}

            # lane_id
            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(do_id, shape_index, lanes)

            results.append({
                "id":      do_id,
                "name":    do_name,
                "type":    "dataObject",
                "subType": "none",
                "incoming": assoc["incoming"],
                "outgoing": assoc["outgoing"],
                "documentation": documentation,
                "extensionElements": ext,
                "position": position,
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           do_name,
                }
            })

    return results


# ─────────────────────────────────────────────────────────────
# BAGIAN 2: PARSE DATA STORE REFERENCES
# ─────────────────────────────────────────────────────────────

def parse_data_stores(
    root: ET.Element,
    definitions: Dict[str, dict],
    data_assoc_index: Optional[Dict[str, dict]] = None,
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse semua <dataStoreReference> dari seluruh <process>.

    Schema output setiap item:
    {
        "id": str,
        "name": str,                  ← diambil dari dataStore global jika kosong
        "type": "dataStoreReference",
        "subType": "none",
        "incoming": [task_id, ...],   ← dari dataOutputAssociation.targetRef == self.id
        "outgoing": [task_id, ...],   ← dari dataInputAssociation.sourceRef == self.id
        "documentation": str,
        "extensionElements": {...},
        "position": {"bounds": {...}},
        "properties": {
            "pool_processRef": str,
            "lane_id": str | None,
            "label": str | None
        }
    }

    Notes
    -----
    <dataStoreReference> dapat memiliki atribut dataStoreRef yang menunjuk ke
    <dataStore> global (di root, bukan di process). Jika name kosong,
    kita fallback ke name dari dataStore global tersebut.
    """
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

    if data_assoc_index is None:
        data_assoc_index = build_data_association_index(root)

    # Build index dataStore global {id -> name}
    global_ds: Dict[str, str] = {}
    for ds in root.findall(_bpmn("dataStore")):
        ds_id   = ds.attrib.get("id", "")
        ds_name = ds.attrib.get("name", "") or ""
        if ds_id:
            global_ds[ds_id] = ds_name

    results: List[dict] = []

    for process in root.findall(_bpmn("process")):
        process_id = process.attrib.get("id", "")
        if called_process_ids and process_id in called_process_ids:
            continue

        for dsr in process.findall(_bpmn("dataStoreReference")):
            dsr_id   = dsr.attrib.get("id", "")
            dsr_name = dsr.attrib.get("name", "") or None

            # Fallback: ambil name dari dataStore global
            if not dsr_name:
                ds_ref = dsr.attrib.get("dataStoreRef", "")
                dsr_name = global_ds.get(ds_ref, "") or None

            # documentation
            doc_elem = dsr.find(_bpmn("documentation"))
            documentation = None
            if doc_elem is not None and doc_elem.text:
                documentation = doc_elem.text.strip()

            # extensionElements
            ext = build_extension_elements(dsr, definitions)

            # incoming / outgoing
            assoc = data_assoc_index.get(dsr_id, {"incoming": [], "outgoing": []})

            # position
            bounds = _get_bounds(dsr_id, shape_index)
            position = {"bounds": bounds} if bounds else {"bounds": None}

            # lane_id
            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(dsr_id, shape_index, lanes)

            results.append({
                "id":      dsr_id,
                "name":    dsr_name,
                "type":    "dataStoreReference",
                "subType": "none",
                "incoming": assoc["incoming"],
                "outgoing": assoc["outgoing"],
                "documentation": documentation,
                "extensionElements": ext,
                "position": position,
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           dsr_name,
                }
            })

    return results


# ─────────────────────────────────────────────────────────────
# BAGIAN 3: PARSE TEXT ANNOTATIONS
# ─────────────────────────────────────────────────────────────

def parse_annotations(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse semua <textAnnotation> dari seluruh <process>.

    Schema output setiap item:
    {
        "id": str,
        "name": str,           ← isi dari <text> child (teks annotasi)
        "type": "textAnnotation",
        "subType": "none",
        "incoming": [],        ← annotation tidak punya data association
        "outgoing": [],
        "documentation": str,
        "extensionElements": {...},
        "position": {"bounds": {...}},
        "properties": {
            "pool_processRef": str,
            "lane_id": str | None,
            "label": str | None
        }
    }

    Notes
    -----
    - textAnnotation tidak punya <incoming>/<outgoing> BPMN standar.
    - Teks annotation ada di child <text>, bukan atribut 'name'.
    - Hubungannya dengan elemen lain diwakili oleh <association> connector
      (bukan data association), sehingga incoming/outgoing = [].
    """
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

    results: List[dict] = []

    for process in root.findall(_bpmn("process")):
        process_id = process.attrib.get("id", "")
        if called_process_ids and process_id in called_process_ids:
            continue

        for ta in process.findall(_bpmn("textAnnotation")):
            ta_id = ta.attrib.get("id", "")

            # Teks annotation ada di child <text>
            text_el = ta.find(_bpmn("text"))
            ta_name = None
            if text_el is not None and text_el.text:
                ta_name = text_el.text.strip()

            # documentation
            doc_elem = ta.find(_bpmn("documentation"))
            documentation = None
            if doc_elem is not None and doc_elem.text:
                documentation = doc_elem.text.strip()

            # extensionElements (annotation punya BizagiProperties tapi
            # umumnya tidak punya ExtendedAttributeValues)
            ext = build_extension_elements(ta, definitions)

            # position
            bounds = _get_bounds(ta_id, shape_index)
            position = {"bounds": bounds} if bounds else {"bounds": None}

            # lane_id
            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(ta_id, shape_index, lanes)

            results.append({
                "id":      ta_id,
                "name":    ta_name,
                "type":    "textAnnotation",
                "subType": "none",
                "incoming": [],
                "outgoing": [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": position,
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           ta_name,
                }
            })

    return results


# ─────────────────────────────────────────────────────────────
# BAGIAN 4 – ENTRY POINT
# ─────────────────────────────────────────────────────────────

def parse_artifacts(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> dict:
    """
    Entry point untuk parsing keseluruhan bagian Artifacts.

    Parameters
    ----------
    root               : root elemen XML <definitions>
    definitions        : hasil parse_extended_attribute_definitions dari collaboration
    lanes              : list of lane dict dari parse_lanes (untuk find_lane_for_object)
    shape_index        : hasil build_shape_index (untuk posisi dan lane detection)
    called_process_ids : set of process IDs yang di-call oleh callActivity (pola Bonita)
                         Elemen dari process-process ini tidak dimasukkan ke top-level.

    Returns
    -------
    dict
        {
            "dataobject":  [...],
            "datastore":   [...],
            "annotation":  [...]
        }
    """
    # Build sekali, dipakai oleh dataObject dan dataStore
    data_assoc_index = build_data_association_index(root)

    return {
        "dataObject": parse_data_objects(
            root, definitions, data_assoc_index, lanes, shape_index, called_process_ids
        ),
        "dataStore": parse_data_stores(
            root, definitions, data_assoc_index, lanes, shape_index, called_process_ids
        ),
        "annotation": parse_annotations(
            root, definitions, lanes, shape_index, called_process_ids
        ),
    }