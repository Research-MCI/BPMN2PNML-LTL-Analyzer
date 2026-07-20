"""
Gateway Helper
Helper untuk handle complex gateway transformations
Terutama untuk Exclusive Gateway (Decision & Merge)
"""
from typing import List, Tuple, Dict, Any
import logging

from bpmn_petrinet.core.models.json_model import BPMNDiagram, BPMNElement, Gateway, SequenceFlow
from bpmn_petrinet.core.models.petri_net_model import PetriNet, Place, Transition, Arc


logger = logging.getLogger(__name__)


class GatewayHelper:
    """
    Helper untuk gateway transformations
    
    Khusus menangani:
    - Exclusive Decision (Diverging): Buat multiple transitions
    - Exclusive Merge (Converging): Buat multiple transitions
    """
    
    @staticmethod
    def get_gateway_paths(diagram: BPMNDiagram, gateway: Gateway, 
                         direction: str) -> List[Tuple[str, str]]:
        """
        Get paths dari gateway
        
        Args:
            diagram: BPMN diagram
            gateway: Gateway element
            direction: 'outgoing' atau 'incoming'
        
        Returns:
            List of (flow_id, next_element_id) tuples
        """
        paths = []
        
        if direction == 'outgoing':
            flows = diagram.get_outgoing_flows(gateway.id)
            for flow in flows:
                paths.append((flow.id, flow.target_ref))
        
        elif direction == 'incoming':
            flows = diagram.get_incoming_flows(gateway.id)
            for flow in flows:
                paths.append((flow.id, flow.source_ref))
        
        return paths
    
    @staticmethod
    def create_exclusive_decision_structure(
        petri_net: PetriNet,
        diagram: BPMNDiagram,
        gateway: Gateway,
        incoming_place: Place
    ) -> Dict[str, Any]:
        """
        Create structure untuk Exclusive Decision (Diverging)
        
        Rule #8: Exclusive Decision
        P(x,D) -> t_choice_n[τ] -> P_chosen_n
        
        Buat 1 silent transition per outgoing path
        
        Args:
            petri_net: Petri net being built
            diagram: BPMN diagram
            gateway: Exclusive gateway (diverging)
            incoming_place: Place sebelum gateway
        
        Returns:
            Dictionary dengan transitions, places, arcs yang dibuat
        """
        from bpmn_petrinet.core.transformers.helpers.naming_helper import NamingHelper
        
        transitions = []
        places = []
        arcs = []
        
        # Get outgoing paths
        outgoing_flows = diagram.get_outgoing_flows(gateway.id)
        
        logger.info(f"Creating Exclusive Decision for {gateway.id}: "
                   f"{len(outgoing_flows)} paths")
        
        for flow in outgoing_flows:
            target_element_id = flow.target_ref
            
            # Create silent transition untuk path ini
            trans_id = NamingHelper.get_exclusive_decision_transition_id(
                gateway.id, flow.id
            )
            
            transition = Transition(
                id=trans_id,
                label=None  # Silent (tau)
            )
            petri_net.add_transition(transition)
            transitions.append(transition)
            
            # ✅ FIX: Get outgoing place (sudah pre-created dari flow)
            place_id = flow.id
            place = petri_net.get_place(place_id)
            
            if not place:
                # ⚠️ Seharusnya tidak terjadi jika pre-create sudah jalan
                logger.warning(f"Place {place_id} not found! Creating new place.")
                place = Place(
                    id=place_id,
                    name=flow.name or f"p_{flow.id[:8]}",
                    tokens=0
                )
                petri_net.add_place(place)
            
            places.append(place)
            
            # Create arcs
            # incoming_place -> transition
            arc1 = Arc(source=incoming_place.id, target=transition.id)
            petri_net.add_arc(
                source=incoming_place.id,
                target=transition.id,
                weight=1
            )
            arcs.append(arc1)
            
            # transition -> outgoing_place
            arc2 = Arc(source=transition.id, target=place.id)
            petri_net.add_arc(
                source=transition.id,
                target=place.id,
                weight=1
            )
            arcs.append(arc2)
            
            logger.debug(f"  Path: {incoming_place.id} → {trans_id} → {place_id}")
        
        return {
            'transitions': transitions,
            'places': places,
            'arcs': arcs,
            'gateway_id': gateway.id,
            'path_count': len(outgoing_flows)
        }
    
    @staticmethod
    def create_exclusive_merge_structure(
        petri_net: PetriNet,
        diagram: BPMNDiagram,
        gateway: Gateway,
        outgoing_place: Place
    ) -> Dict[str, Any]:
        """
        Create structure untuk Exclusive Merge (Converging)
        
        Rule #9: Exclusive Merge
        P_choosing_n -> t_chosen_n[τ] -> P(M,y)
        
        Buat 1 silent transition per incoming path
        
        Args:
            petri_net: Petri net being built
            diagram: BPMN diagram
            gateway: Exclusive gateway (converging)
            outgoing_place: Place setelah gateway
        
        Returns:
            Dictionary dengan transitions, places, arcs yang dibuat
        """
        from bpmn_petrinet.core.transformers.helpers.naming_helper import NamingHelper
        
        transitions = []
        places = []
        arcs = []
        
        # Get incoming paths
        incoming_flows = diagram.get_incoming_flows(gateway.id)
        
        logger.info(f"Creating Exclusive Merge for {gateway.id}: "
                   f"{len(incoming_flows)} paths")
        
        for flow in incoming_flows:
            source_element_id = flow.source_ref
            
            # ✅ FIX: Get incoming place (sudah pre-created dari flow)
            place_id = flow.id
            place = petri_net.get_place(place_id)
            
            if not place:
                # ⚠️ Seharusnya tidak terjadi jika pre-create sudah jalan
                logger.warning(f"Place {place_id} not found! Creating new place.")
                place = Place(
                    id=place_id,
                    name=flow.name or f"p_{flow.id[:8]}",
                    tokens=0
                )
                petri_net.add_place(place)
            
            places.append(place)
            
            # Create silent transition untuk path ini
            trans_id = NamingHelper.get_exclusive_merge_transition_id(
                gateway.id, flow.id
            )
            
            transition = Transition(
                id=trans_id,
                label=None  # Silent (tau)
            )
            petri_net.add_transition(transition)
            transitions.append(transition)
            
            # Create arcs
            # incoming_place -> transition
            arc1 = Arc(source=place.id, target=transition.id)
            petri_net.add_arc(
                source=place.id,
                target=transition.id,
                weight=1
            )
            arcs.append(arc1)
            
            # transition -> outgoing_place
            arc2 = Arc(source=transition.id, target=outgoing_place.id)
            petri_net.add_arc(
                source=transition.id,
                target=outgoing_place.id,
                weight=1
            )
            arcs.append(arc2)
            
            logger.debug(f"  Path: {place_id} → {trans_id} → {outgoing_place.id}")
        
        return {
            'transitions': transitions,
            'places': places,
            'arcs': arcs,
            'gateway_id': gateway.id,
            'path_count': len(incoming_flows)
        }