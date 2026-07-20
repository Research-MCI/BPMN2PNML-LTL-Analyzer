"""
PNML Exporter WITHOUT Graphics
Export Petri Net ke PNML format WITHOUT layout/positioning (structure only)
"""
import logging
from pathlib import Path

from bpmn_petrinet.core.models.petri_net_model import PetriNet
from .pnml_builder import PNMLBuilder
from .pnml_constants import PETRI_NET_TYPE, PNML_ID


logger = logging.getLogger(__name__)


class PNMLExporterNoGraphics:
    """
    Exporter untuk transform PetriNet ke PNML format WITHOUT GRAPHICS
    
    Features:
    - Export places dengan initial marking (NO position)
    - Export transitions (labeled & silent) (NO position)
    - Export arcs
    - NO graphics information (pure structure)
    - Minimal PNML format (smaller file size)
    - PNML format validation
    """
    
    def __init__(self, petri_net: PetriNet):
        """
        Initialize PNML Exporter WITHOUT Graphics
        
        Args:
            petri_net: PetriNet object to export
        """
        self.petri_net = petri_net
        self.builder = PNMLBuilder()
        
        logger.info(f"Initialized PNML Exporter WITHOUT GRAPHICS for: {petri_net.name}")
    
    def export_to_file(self, output_path: str) -> bool:
        """
        Export Petri Net ke PNML file
        
        Args:
            output_path: Path untuk output file
        
        Returns:
            True jika berhasil, False jika gagal
        """
        try:
            logger.info(f"Starting PNML export to: {output_path}")
            
            # Generate XML content
            pnml_content = self.export_to_string()
            
            # Write to file
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(pnml_content)
            
            logger.info(f"✅ Successfully exported PNML to: {output_path}")
            logger.info(f"   Places: {len(self.petri_net.places)}")
            logger.info(f"   Transitions: {len(self.petri_net.transitions)}")
            logger.info(f"   Arcs: {len(self.petri_net.arcs)}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export PNML: {e}")
            return False
    
    def export_to_string(self) -> str:
        """
        Export Petri Net ke PNML string WITHOUT GRAPHICS
        
        Returns:
            PNML XML as string (structure only)
        """
        logger.info("Generating PNML XML structure WITHOUT GRAPHICS...")
        
        # Build XML structure (NO position calculation needed)
        root = self.builder.create_pnml_root(PETRI_NET_TYPE, PNML_ID)
        net = self.builder.create_net_element(root)
        
        # Export places WITHOUT positions
        logger.info(f"Exporting {len(self.petri_net.places)} places WITHOUT graphics...")
        self._export_places_no_graphics(net)
        
        # Export transitions WITHOUT positions
        logger.info(f"Exporting {len(self.petri_net.transitions)} transitions WITHOUT graphics...")
        self._export_transitions_no_graphics(net)
        
        # Export arcs
        logger.info(f"Exporting {len(self.petri_net.arcs)} arcs...")
        self._export_arcs(net)
        
        # Prettify XML
        xml_string = self.builder.prettify_xml(root)
        
        logger.info("✅ PNML generation WITHOUT GRAPHICS complete")
        return xml_string
    
    def _export_places_no_graphics(self, parent):
        """Export all places to PNML WITHOUT graphics information"""
        for place in self.petri_net.places.values():
            self.builder.create_place_element(
                parent,
                place_id=place.id,
                name=place.name or place.id,
                tokens=place.tokens,
                position=None,  # NO position
                dimension=None  # NO dimension
            )
            
            logger.debug(f"  Exported place: {place.id} (tokens={place.tokens}, NO graphics)")
    
    def _export_transitions_no_graphics(self, parent):
        """Export all transitions to PNML WITHOUT graphics information"""
        for transition in self.petri_net.transitions.values():
            self.builder.create_transition_element(
                parent,
                transition_id=transition.id,
                label=transition.label,  # None for silent transitions
                position=None,  # NO position
                dimension=None  # NO dimension
            )
            
            label_info = "silent" if not transition.label else f"label={transition.label}"
            logger.debug(f"  Exported transition: {transition.id} ({label_info}, NO graphics)")
    
    def _export_arcs(self, parent):
        """Export all arcs to PNML"""
        # Check if arcs is dict or list
        arcs = self.petri_net.arcs.values() if isinstance(self.petri_net.arcs, dict) else self.petri_net.arcs
        
        for arc in arcs:
            # Generate arc ID if not exists
            arc_id = getattr(arc, 'id', None)
            if not arc_id:
                # Generate ID from source and target
                arc_id = f"arc_{arc.source}_to_{arc.target}"
            
            self.builder.create_arc_element(
                parent,
                arc_id=arc_id,
                source_id=arc.source,
                target_id=arc.target
            )
            
            logger.debug(f"  Exported arc: {arc_id} ({arc.source} -> {arc.target})")