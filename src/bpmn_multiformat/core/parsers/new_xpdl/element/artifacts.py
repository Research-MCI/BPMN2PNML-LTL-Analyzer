"""
artifacts.py  (new_xpdl)
========================
Parser untuk Artifacts XPDL (Bizagi):
  - DataObject   → <WorkflowProcess><DataObjects><DataObject>
  - DataStore    → <WorkflowProcess><DataStoreReferences><DataStoreReference>
                   (fallback ke <Package><DataStores><DataStore> untuk nama)
  - Annotation   → <Package><Artifacts><Artifact ArtifactType="Annotation">
                   (XPDL menyimpan annotation di Package level, bukan process)

DataAssociation (incoming/outgoing DataObject):
  XPDL: <WorkflowProcess><DataAssociations><DataAssociation From To>
  - From = DataOutput id (yang linked ke Activity via OutputSet/Output)
  - To   = DataObject id
  Atau: <Activity><OutputSets><OutputSet><Output ArtifactId>

Untuk kesederhanaan: incoming/outgoing DataObject diisi [] karena
XPDL DataAssociation model sangat berbeda dari BPMN dataInputAssociation.
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


def _get_bounds(elem_id: str, shape_index: Optional[Dict[str, dict]]) -> Optional[dict]:
    if shape_index is None:
        return None
    entry = shape_index.get(elem_id)
    return entry.get("bounds") if entry else None


def parse_data_objects(
    root: ET.Element,
    definitions: Dict[str, dict],
    data_assoc_index: Optional[Dict[str, dict]] = None,
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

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

        data_objs = wp.find(_xpdl("DataObjects"))
        if data_objs is None:
            data_objs = wp.find("DataObjects")
        if data_objs is None:
            continue

        for do in data_objs:
            if _local(do.tag) != "DataObject":
                continue

            do_id   = do.attrib.get("Id", "") or do.attrib.get("id", "")
            do_name = do.attrib.get("Name", "") or None

            doc_elem = do.find(_xpdl("Object"))
            if doc_elem is not None:
                doc_inner = doc_elem.find(_xpdl("Documentation")) or doc_elem.find("Documentation")
                documentation = doc_inner.text.strip() if (doc_inner is not None and doc_inner.text) else None
            else:
                documentation = None

            ext = build_extension_elements(do, definitions)

            bounds = _get_bounds(do_id, shape_index)
            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(do_id, shape_index, lanes)

            results.append({
                "id":      do_id,
                "name":    do_name,
                "type":    "dataObject",
                "subType": "none",
                "incoming": [],
                "outgoing": [],
                "documentation": documentation,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           do_name,
                }
            })

    return results


def parse_data_stores(
    root: ET.Element,
    definitions: Dict[str, dict],
    data_assoc_index: Optional[Dict[str, dict]] = None,
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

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

        ds_refs = wp.find(_xpdl("DataStoreReferences"))
        if ds_refs is None:
            ds_refs = wp.find("DataStoreReferences")
        if ds_refs is None:
            continue

        for dsr in ds_refs:
            if _local(dsr.tag) != "DataStoreReference":
                continue

            dsr_id   = dsr.attrib.get("Id", "") or dsr.attrib.get("id", "")
            dsr_name = dsr.attrib.get("Name", "") or None

            ext = build_extension_elements(dsr, definitions)
            bounds  = _get_bounds(dsr_id, shape_index)
            lane_id = None
            if lanes and shape_index:
                lane_id = find_lane_for_object(dsr_id, shape_index, lanes)

            results.append({
                "id":      dsr_id,
                "name":    dsr_name,
                "type":    "dataStoreReference",
                "subType": "none",
                "incoming": [],
                "outgoing": [],
                "documentation": None,
                "extensionElements": ext,
                "position": {"bounds": bounds},
                "properties": {
                    "pool_processRef": process_id or None,
                    "lane_id":         lane_id,
                    "label":           dsr_name,
                }
            })

    return results


def parse_annotations(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> List[dict]:
    """
    Parse <Artifact ArtifactType="Annotation"> dari Package level <Artifacts>.
    Nama annotation ada di atribut TextAnnotation.
    """
    from .extendedAttribute import build_extension_elements
    from .helper import find_lane_for_object

    results: List[dict] = []

    artifacts_elem = root.find(_xpdl("Artifacts"))
    if artifacts_elem is None:
        artifacts_elem = root.find("Artifacts")
    if artifacts_elem is None:
        return results

    for art in artifacts_elem:
        if _local(art.tag) != "Artifact":
            continue
        if art.attrib.get("ArtifactType", "").lower() != "annotation":
            continue

        art_id   = art.attrib.get("Id", "") or art.attrib.get("id", "")
        art_name = art.attrib.get("TextAnnotation", "") or None

        ext = build_extension_elements(art, definitions)
        bounds  = _get_bounds(art_id, shape_index)
        lane_id = None
        if lanes and shape_index:
            lane_id = find_lane_for_object(art_id, shape_index, lanes)

        results.append({
            "id":      art_id,
            "name":    art_name,
            "type":    "textAnnotation",
            "subType": "none",
            "incoming": [],
            "outgoing": [],
            "documentation": None,
            "extensionElements": ext,
            "position": {"bounds": bounds},
            "properties": {
                "pool_processRef": None,
                "lane_id":         lane_id,
                "label":           art_name,
            }
        })

    return results


def parse_artifacts(
    root: ET.Element,
    definitions: Dict[str, dict],
    lanes: Optional[List[dict]] = None,
    shape_index: Optional[Dict[str, dict]] = None,
    called_process_ids: Optional[set] = None
) -> dict:
    return {
        "dataObject": parse_data_objects(
            root, definitions, None, lanes, shape_index, called_process_ids
        ),
        "dataStore": parse_data_stores(
            root, definitions, None, lanes, shape_index, called_process_ids
        ),
        "annotation": parse_annotations(
            root, definitions, lanes, shape_index, called_process_ids
        ),
    }