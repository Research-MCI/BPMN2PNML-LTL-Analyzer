from .helper import children, child


# ─────────────────────────────────────────────────────────────
# EXTENDED ATTRIBUTE BUILDER
# ─────────────────────────────────────────────────────────────

def build_extension_elements(shape) -> dict:
    """
    VDX Visio (stencil non-Bizagi) umumnya tidak punya extended attribute.
    Kembalikan struktur kosong yang sesuai schema agar kontrak tetap utuh.
    Jika ada <Prop> bermakna yang terisi, petakan ke extendedAttributeValues.
    """
    vals = []
    for p in children(shape, "Prop"):
        v = child(p, "Value")
        if v is not None and v.text and v.text.strip():
            vals.append({
                "id":           p.get("Name", ""),
                "type":         "string",
                "content":      v.text.strip(),
                "displayValue": v.text.strip(),
                "tableValues":  {"RowValues": []},
            })
    return {
        "extendedAttributeDefinition": [],
        "extendedAttributeValues":     vals,
    }
