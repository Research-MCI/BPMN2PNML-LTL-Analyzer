"""
Rule #1: Start Event Transformer
Formula: P(s)[1] -> t(s) -> P(s,y)

Transformasi:
- Create initial place P(s) dengan 1 token (initial marking)
- Create transition t(s) dari start event
- Create outgoing place P(s,y) dari sequence flow
- Connect: P(s) -> t(s) -> P(s,y)
- Transfer layout info dari BPMN graphics
"""
from typing import Dict, Any
import logging

from bpmn_petrinet.core.models.json_model import BPMNElement, StartEvent
from bpmn_petrinet.core.models.petri_net_model import Place, Transition, Arc
from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer
from bpmn_petrinet.core.transformers.helpers.naming_helper import NamingHelper
from bpmn_petrinet.core.transformers.helpers import LayoutHelper


logger = logging.getLogger(__name__)


class StartEventTransformer(BaseTransformer):
    """
    Transformer untuk Start Event
    Rule #1: Simple transformation with layout
    """
    
    def can_transform(self, element: BPMNElement) -> bool:
        """Check if element is StartEvent"""
        return isinstance(element, StartEvent)
    
    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform Start Event ke Petri Net
        
        P(s)[1] -> t(s) -> P(s,y)
        
        Args:
            element: StartEvent
        
        Returns:
            Dict dengan places, transitions, arcs
        """
        if not self.can_transform(element):
            raise ValueError(f"Cannot transform {element.__class__.__name__}")
        
        self.logger.info(f"Transforming Start Event: {element.id}")
        
        places = []
        transitions = []
        arcs = []
        
        # Extract graphics info dari BPMN element
        graphics = LayoutHelper.extract_bpmn_layout(element)
        
        # 1. Create initial place P(s) dengan 1 token
        start_place_id = NamingHelper.get_start_place_id(element.id)
        start_place = Place(
            id=start_place_id,
            name=f"start_p",
            tokens=1  # Initial marking!
        )
        
        # Set position untuk initial place (left of start event)
        if graphics:
            place_position = LayoutHelper.calculate_place_position_left(
                graphics['x'],
                graphics['y'],
                graphics['height']
            )
            LayoutHelper.set_place_layout(start_place, place_position)
            self.logger.debug(f"  Set initial place position: {place_position}")
        
        self.petri_net.add_place(start_place)
        places.append(start_place)
        
        # Mark as initial marking
        self.petri_net.set_initial_marking(start_place_id, 1)
        
        self.logger.debug(f"  Created initial place: {start_place_id} [tokens=1]")
        
        # 2. Create transition t(s) dari start event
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
        
        # 3. Create outgoing place(s) P(s,y) dari sequence flows
        outgoing_flows = self.diagram.get_outgoing_flows(element.id)
        
        for flow in outgoing_flows:
            place = self.petri_net.get_place(flow.id)
            if place:
                places.append(place)
                self.logger.debug(f"  Using pre-created place: {place.id}")
        
        # 4. Create arcs: P(s) -> t(s) -> P(s,y)
        # Arc: start_place -> transition
        arc1 = self.create_arc(start_place.id, transition.id)
        arcs.append(arc1)
        
        # Arc: transition -> outgoing places
        for flow in outgoing_flows:
            arc2 = self.create_arc(transition.id, flow.id)
            arcs.append(arc2)
        
        self.logger.info(f"✅ Transformed Start Event: {element.id} "
                        f"(1 place [initial], 1 transition, {len(outgoing_flows)} outgoing places)")
        
        return {
            'places': places,
            'transitions': transitions,
            'arcs': arcs,
            'initial_place': start_place.id
        }