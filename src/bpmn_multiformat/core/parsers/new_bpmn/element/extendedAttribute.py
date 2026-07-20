import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

# Namespace Bizagi
_NS = {"bizagi": "http://www.bizagi.com/bpmn20"}


# ─────────────────────────────────────────────────────────────
# BAGIAN 1 – PARSE DEFINITIONS (dipanggil satu kali dari collaboration)
# ─────────────────────────────────────────────────────────────

def _parse_column_attribute(col: ET.Element) -> dict:
    """
    Parse satu <bizagi:ColumnAttribute> menjadi dict sesuai format JSON.
    Schema output:
        {
            "id": str,
            "type": str,
            "name": str,
            "description": str,
            "options": list[str],
            "tableColumns": {}   <- ColumnAttribute tidak punya nested tableColumns
        }
    """
    col_id   = col.attrib.get("Id", "")
    col_type = col.attrib.get("Type", "")
    col_name = col.findtext("bizagi:Name", default="", namespaces=_NS)
    col_desc = col.findtext("bizagi:Description", default="", namespaces=_NS)

    opts_elem = col.find("bizagi:Options", _NS)
    options: List[str] = []
    if opts_elem is not None:
        options = [s.text for s in opts_elem.findall("bizagi:string", _NS) if s.text is not None]

    return {
        "id":          col_id,
        "type":        col_type,
        "name":        col_name,
        "description": col_desc,
        "options":     options,
        "tableColumns": {}
    }


def _parse_one_definition(def_elem: ET.Element) -> dict:
    """
    Parse satu <bizagi:BizagiExtendedAttributeDefinition> menjadi dict.
    Schema output:
        {
            "id": str,
            "type": str,
            "name": str,
            "description": str,
            "options": list[str],
            "tableColumns": list[dict]   <- list ColumnAttribute jika ada, else []
        }
    """
    attr_id   = def_elem.attrib.get("Id", "")
    attr_type = def_elem.attrib.get("Type", "")
    name_elem = def_elem.find("bizagi:Name", _NS)
    desc_elem = def_elem.find("bizagi:Description", _NS)

    # options
    opts_elem = def_elem.find("bizagi:Options", _NS)
    options: List[str] = []
    if opts_elem is not None:
        options = [s.text for s in opts_elem.findall("bizagi:string", _NS) if s.text is not None]

    # tableColumns (hanya langsung di bawah elemen ini, bukan nested)
    table_cols_elem = def_elem.find("bizagi:TableColumns", _NS)
    table_columns: List[dict] = []
    if table_cols_elem is not None:
        for col in table_cols_elem.findall("bizagi:ColumnAttribute", _NS):
            table_columns.append(_parse_column_attribute(col))

    return {
        "id":           attr_id,
        "type":         attr_type,
        "name":         name_elem.text if name_elem is not None else "",
        "description":  desc_elem.text if desc_elem is not None else "",
        "options":      options,
        "tableColumns": table_columns
    }


def parse_extended_attribute_definitions(collab_elem: ET.Element) -> Dict[str, dict]:
    """
    Parse seluruh <bizagi:BizagiExtendedAttributeDefinition> dari elemen collaboration.

    Returns
    -------
    dict
        Key = Id definisi (str)
        Value = dict definisi (termasuk tableColumns sebagai list)

    Notes
    -----
    - Definisi-definisi ini disimpan di collaboration-level extensionElements,
      bukan di masing-masing elemen BPMN.
    - ColumnAttribute juga dimasukkan ke flat dict agar bisa di-lookup by Id
      saat menyusun tableValues.
    """
    definitions: Dict[str, dict] = {}

    for def_elem in collab_elem.findall(".//bizagi:BizagiExtendedAttributeDefinition", _NS):
        parsed = _parse_one_definition(def_elem)
        definitions[parsed["id"]] = parsed

        # Masukkan juga ColumnAttribute ke flat dict untuk lookup saat parse values
        table_cols_elem = def_elem.find("bizagi:TableColumns", _NS)
        if table_cols_elem is not None:
            for col in table_cols_elem.findall("bizagi:ColumnAttribute", _NS):
                col_parsed = _parse_column_attribute(col)
                # Hanya masukkan jika belum ada (hindari overwrite oleh definisi lain)
                if col_parsed["id"] not in definitions:
                    definitions[col_parsed["id"]] = col_parsed

    return definitions


# ─────────────────────────────────────────────────────────────
# BAGIAN 2 – PARSE VALUES (dipanggil per-elemen BPMN)
# ─────────────────────────────────────────────────────────────

def _parse_row_values(row_elem: ET.Element, definitions: Dict[str, dict]) -> List[dict]:
    """
    Parse satu <bizagi:RowValues> menjadi list cell.
    Schema setiap cell:
        {
            "id": str,
            "type": str,
            "name": str,   <- dari definitions lookup
            "content": str
        }
    """
    cells = []
    for cell in row_elem.findall("bizagi:ExtendedAttributeValue", _NS):
        cell_id   = cell.attrib.get("Id", "")
        cell_type = cell.attrib.get("Type", "")
        cell_name = definitions.get(cell_id, {}).get("name", "")
        content   = cell.findtext("bizagi:Content", default="", namespaces=_NS) or ""
        cells.append({
            "id":      cell_id,
            "type":    cell_type,
            "name":    cell_name,
            "content": content
        })
    return cells


def parse_extended_attribute_values(
    ext_elem: ET.Element,
    definitions: Dict[str, dict]
) -> List[dict]:
    """
    Parse seluruh <bizagi:BizagiExtendedAttributeValue> di dalam satu elemen BPMN.

    Parameters
    ----------
    ext_elem : ET.Element
        Elemen BPMN yang mengandung <extensionElements> (mis. startEvent, task, dll.)
    definitions : dict
        Hasil dari parse_extended_attribute_definitions(), dipakai untuk lookup nama.

    Returns
    -------
    list of dict
        Schema setiap item:
        {
            "id": str,
            "type": str,
            "content": str,
            "displayValue": str,
            "tableValues": {
                "rowValues": [
                    [ { "id", "type", "name", "content" }, ... ],  <- baris 1
                    [ ... ],                                        <- baris 2
                    ...
                ]
            }
        }

    Notes
    -----
    - tableValues.rowValues adalah list-of-list: tiap item luar = satu baris tabel,
      tiap item dalam = satu cell dalam baris tersebut.
    - Kalau tidak ada tabel (TableValues self-closing), rowValues = [].
    """
    results = []

    # Cari extensionElements LANGSUNG (direct child), bukan rekursif.
    # Ini penting untuk menghindari terbacanya extensionElements milik
    # child element (misalnya dataObject di dalam subProcess).
    ext_node = ext_elem.find("{http://www.omg.org/spec/BPMN/20100524/MODEL}extensionElements")
    if ext_node is None:
        # Fallback: coba tanpa namespace (untuk format lain)
        ext_node = ext_elem.find("extensionElements")
    if ext_node is None:
        return []

    # Cari BizagiExtendedAttributeValues hanya di dalam extensionElements ini
    values_root = ext_node.find(".//bizagi:BizagiExtendedAttributeValues", _NS)
    if values_root is None:
        return []

    for val in values_root.findall("bizagi:BizagiExtendedAttributeValue", _NS):
        attr_id   = val.attrib.get("Id", "")
        attr_type = val.attrib.get("Type", "")
        content   = val.findtext("bizagi:Content", default="", namespaces=_NS) or ""
        display   = val.findtext("bizagi:DisplayValue", default="", namespaces=_NS) or ""

        # TableValues
        table_values_elem = val.find("bizagi:TableValues", _NS)
        row_values_list: List[List[dict]] = []

        if table_values_elem is not None:
            for row_elem in table_values_elem.findall("bizagi:RowValues", _NS):
                row_values_list.append(_parse_row_values(row_elem, definitions))

        results.append({
            "id":           attr_id,
            "type":         attr_type,
            "content":      content,
            "displayValue": display,
            "tableValues": {
                "rowValues": row_values_list
            }
        })

    return results


# ─────────────────────────────────────────────────────────────
# BAGIAN 3 – BUILD extensionElements (helper untuk parser utama)
# ─────────────────────────────────────────────────────────────

def build_extension_elements(
    bpmn_elem: ET.Element,
    definitions: Dict[str, dict],
    element_type: Optional[str] = None
) -> dict:
    """
    Menyusun bagian 'extensionElements' dari output JSON untuk satu elemen BPMN.

    Parameters
    ----------
    bpmn_elem : ET.Element
        Elemen BPMN (startEvent, task, sequenceFlow, participant, lane, dll.)
    definitions : dict
        Seluruh definisi dari collaboration (hasil parse_extended_attribute_definitions).
    element_type : str, optional
        Tipe elemen BPMN untuk memfilter definisi yang relevan berdasarkan ElementTypes.
        Jika None, semua definisi yang ID-nya ada di values akan disertakan.

    Returns
    -------
    dict
        {
            "extendedAttributeDefinition": [...],
            "extendedAttributeValues": [...]
        }
    """
    # 1. Parse values dari elemen ini terlebih dahulu
    values = parse_extended_attribute_values(bpmn_elem, definitions)

    # 2. Kumpulkan set ID yang benar-benar punya value di elemen ini
    value_ids = {v["id"] for v in values}

    # 3. Filter definisi yang relevan:
    #    - Jika element_type diberikan, pakai ElementTypes untuk filter
    #    - Jika tidak, pakai ID yang ada di values sebagai fallback
    def _is_relevant(defn: dict) -> bool:
        # Hanya ambil definisi top-level (bukan ColumnAttribute)
        # ColumnAttribute tidak punya "elementTypes" key yang terisi
        if not defn.get("id"):
            return False
        # Jika definisi ini adalah ColumnAttribute (tableColumns kosong dan elementTypes kosong),
        # skip — sudah masuk lewat tableColumns induknya
        if isinstance(defn.get("tableColumns"), dict):
            # ini adalah ColumnAttribute yang masuk ke flat dict
            return False
        return defn["id"] in value_ids

    relevant_defs = [defn for defn in definitions.values() if _is_relevant(defn)]

    return {
        "extendedAttributeDefinition": relevant_defs,
        "extendedAttributeValues":     values
    }
