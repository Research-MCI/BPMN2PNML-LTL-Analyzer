"""
Rule #2: End Event Transformer
Formula: P(x,e) -> t(e) -> P(e)

Transformasi:
- Get incoming place P(x,e) dari sequence flow
- Create transition t(e) dari end event
- Create final place P(e) (final marking)
- Connect: P(x,e) -> t(e) -> P(e)
- Transfer layout info dari BPMN graphics
"""
from typing import Dict, Any
import logging

from bpmn_petrinet.core.models.json_model import BPMNElement, EndEvent
from bpmn_petrinet.core.models.petri_net_model import Place, Transition, Arc
from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer
from bpmn_petrinet.core.transformers.helpers.naming_helper import NamingHelper
from bpmn_petrinet.core.transformers.helpers import LayoutHelper


logger = logging.getLogger(__name__)


class EndEventTransformer(BaseTransformer):
    """
    Transformer untuk End Event
    Rule #2: Simple transformation with layout
    """
    
    def can_transform(self, element: BPMNElement) -> bool:
        """Check if element is EndEvent"""
        return isinstance(element, EndEvent)
    
    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform End Event ke Petri Net
        
        P(x,e) -> t(e) -> P(e)
        
        Args:
            element: EndEvent
        
        Returns:
            Dict dengan places, transitions, arcs
        """
        if not self.can_transform(element):
            raise ValueError(f"Cannot transform {element.__class__.__name__}")
        
        self.logger.info(f"Transforming End Event: {element.id}")
        
        places = []
        transitions = []
        arcs = []
        
        # Extract graphics info dari BPMN element
        graphics = LayoutHelper.extract_bpmn_layout(element)
        
        # 1. Get incoming place P(x,e) - seharusnya sudah dibuat sebelumnya
        incoming_flows = self.diagram.get_incoming_flows(element.id)
        
        if not incoming_flows:
            self.logger.warning(f"End Event {element.id} has no incoming flows!")
        
        # 2. Create transition t(e) dari end event
        transition = self.create_transition(element, is_silent=False)
        
        # Set position untuk transition
        if graphics:
            trans_position, trans_dimension = LayoutHelper.calculate_transition_position_at_element(
                graphics['x'],
                graphics['y'],
                graphics['width'],
                graphics['height']
            )
            LayoutHelper.set_transition_layout(transition, trans_position, trans_dimension)
            self.logger.debug(f"  Set transition position: {trans_position}")
        
        transitions.append(transition)
        
        # 3. Create final place P(e)
        end_place_id = NamingHelper.get_end_place_id(element.id)
        end_place = Place(
            id=end_place_id,
            name=f"end_p",
            tokens=0
        )
        
        # Set position untuk final place (right of end event)
        if graphics:
            place_position = LayoutHelper.calculate_place_position_right(
                graphics['x'],
                graphics['y'],
                graphics['width'],
                graphics['height']
            )
            LayoutHelper.set_place_layout(end_place, place_position)
            self.logger.debug(f"  Set final place position: {place_position}")
        
        self.petri_net.add_place(end_place)
        places.append(end_place)
        
        # Mark as final marking
        self.petri_net.set_final_marking(end_place_id, 1)
                
        self.logger.debug(f"  Created final place: {end_place_id}")
        
        # 4. Create arcs: P(x,e) -> t(e) -> P(e)
        # Arc: incoming places -> transition
        for flow in incoming_flows:
            arc1 = self.create_arc(flow.id, transition.id)
            arcs.append(arc1)
        
        # Arc: transition -> end_place
        arc2 = self.create_arc(transition.id, end_place.id)
        arcs.append(arc2)
        
        self.logger.info(f"✅ Transformed End Event: {element.id} "
                        f"({len(incoming_flows)} incoming places, 1 transition, 1 final place)")
        
        return {
            'places': places,
            'transitions': transitions,
            'arcs': arcs,
            'final_place': end_place.id
        }