"""
extendedAttribute.py  (new_xpdl)
=================================
Parser untuk ExtendedAttributes XPDL (Bizagi).

XPDL menggunakan format flat:
  <ExtendedAttributes>
    <ExtendedAttribute Name="RuntimeProperties" Value="...JSON..." />
  </ExtendedAttributes>

Tidak ada Bizagi-namespace XML extension seperti di BPMN.
Output disesuaikan dengan schema yang sama agar kompatibel dengan parser lain:
  {
      "extendedAttributeDefinition": [],   ← selalu kosong di XPDL
      "extendedAttributeValues": [
          {"name": str, "value": str}, ...
      ]
  }
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

# Namespace XPDL 2.2
_NS_XPDL = "http://www.wfmc.org/2009/XPDL2.2"


def _xpdl(tag: str) -> str:
    return "{%s}%s" % (_NS_XPDL, tag)


# ─────────────────────────────────────────────────────────────
# BAGIAN 1 – DEFINITIONS (tidak ada di XPDL → return kosong)
# ─────────────────────────────────────────────────────────────

def parse_extended_attribute_definitions(root_or_elem: ET.Element) -> Dict[str, dict]:
    """
    XPDL tidak memiliki ExtendedAttributeDefinition global seperti BPMN Bizagi.
    Fungsi ini hanya mengembalikan dict kosong agar kompatibel dengan interface
    yang sama dipakai parser lain (swimlanes, task, dll.).
    """
    return {}


# ─────────────────────────────────────────────────────────────
# BAGIAN 2 – PARSE VALUES per elemen
# ─────────────────────────────────────────────────────────────

def parse_extended_attribute_values(
    xpdl_elem: ET.Element,
    definitions: Dict[str, dict]  # diabaikan di XPDL, ada untuk kompatibilitas
) -> List[dict]:
    """
    Parse <ExtendedAttributes><ExtendedAttribute Name Value> dari satu elemen XPDL.

    Returns
    -------
    list of dict
        [{"name": str, "value": str}, ...]
    """
    results: List[dict] = []

    # Cari <ExtendedAttributes> sebagai direct child
    ext_node = xpdl_elem.find(_xpdl("ExtendedAttributes"))
    if ext_node is None:
        ext_node = xpdl_elem.find("ExtendedAttributes")
    if ext_node is None:
        return results

    for attr in ext_node:
        # Ambil local tag
        local = attr.tag.split("}")[-1] if "}" in attr.tag else attr.tag
        if local != "ExtendedAttribute":
            continue

        name  = attr.attrib.get("Name", "")
        value = attr.attrib.get("Value", "")
        results.append({"name": name, "value": value})

    return results


# ─────────────────────────────────────────────────────────────
# BAGIAN 3 – BUILD extensionElements (helper untuk semua parser)
# ─────────────────────────────────────────────────────────────

def build_extension_elements(
    xpdl_elem: ET.Element,
    definitions: Dict[str, dict],
    element_type: Optional[str] = None
) -> dict:
    """
    Menyusun bagian 'extensionElements' dari output JSON untuk satu elemen XPDL.

    Parameters
    ----------
    xpdl_elem    : elemen XPDL (Activity, Pool, Lane, dll.)
    definitions  : diabaikan di XPDL (ada untuk kompatibilitas interface BPMN)
    element_type : diabaikan di XPDL

    Returns
    -------
    dict
        {
            "extendedAttributeDefinition": [],    ← selalu kosong di XPDL
            "extendedAttributeValues": [
                {"name": str, "value": str}, ...
            ]
        }
    """
    values = parse_extended_attribute_values(xpdl_elem, definitions)
    return {
        "extendedAttributeDefinition": [],
        "extendedAttributeValues":     values,
    }
