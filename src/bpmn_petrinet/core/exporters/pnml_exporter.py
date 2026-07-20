"""
PNML Exporter
Convenience function untuk export Petri Net (structure only, tanpa graphics).
"""
from bpmn_petrinet.core.models.petri_net_model import PetriNet


def export_petri_net_to_pnml(petri_net: PetriNet, output_path: str) -> bool:
    """
    Convenience function untuk export Petri Net ke PNML (tanpa graphics).

    Args:
        petri_net: PetriNet object
        output_path: Output file path

    Returns:
        True jika berhasil
    """
    from .pnml_exporter_no_graphics import PNMLExporterNoGraphics
    exporter = PNMLExporterNoGraphics(petri_net)
    return exporter.export_to_file(output_path)
