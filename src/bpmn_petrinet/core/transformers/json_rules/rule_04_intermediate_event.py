"""
Rule #4: Intermediate Event Transformer
Formula: P(x,i) -> t(i)[τ] -> P(i,y)

Transformasi:
- Get incoming place P(x,i) dari sequence flow
- Create SILENT transition t(i)[τ] (no label)
- Create outgoing place P(i,y) dari sequence flow
- Connect: P(x,i) -> t(i)[τ] -> P(i,y)
- Transfer layout info dari BPMN graphics
"""
from typing import Dict, Any
import logging

from bpmn_petrinet.core.models.json_model import BPMNElement, IntermediateEvent
from bpmn_petrinet.core.models.petri_net_model import Place, Transition, Arc
from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer
from bpmn_petrinet.core.transformers.helpers import LayoutHelper


logger = logging.getLogger(__name__)


class IntermediateEventTransformer(BaseTransformer):
    """
    Transformer untuk Intermediate Event (Throw/Catch)
    Rule #4: Simple transformation dengan SILENT transition and layout
    """
    
    def can_transform(self, element: BPMNElement) -> bool:
        """Check if element is IntermediateEvent"""
        return isinstance(element, IntermediateEvent)
    
    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform Intermediate Event ke Petri Net
        
        P(x,i) -> t(i)[τ] -> P(i,y)
        
        Args:
            element: IntermediateEvent
        
        Returns:
            Dict dengan places, transitions, arcs
        """
        if not self.can_transform(element):
            raise ValueError(f"Cannot transform {element.__class__.__name__}")
        
        self.logger.info(f"Transforming Intermediate Event: {element.id}")
        
        places = []
        transitions = []
        arcs = []
        
        # Extract graphics info dari BPMN element
        graphics = LayoutHelper.extract_bpmn_layout(element)
        
        # 1. Get incoming place P(x,i)
        incoming_flows = self.diagram.get_incoming_flows(element.id)
        
        # 2. Create SILENT transition t(i)[τ]
        transition = self.create_transition(element, is_silent=True)
        
        # Set position untuk transition
        if graphics:
            trans_position, trans_dimension = LayoutHelper.calculate_transition_position_center(
                graphics['x'],
                graphics['y'],
                graphics['width'],
                graphics['height']
            )
            LayoutHelper.set_transition_layout(transition, trans_position, trans_dimension)
            self.logger.debug(f"  Set silent transition position: {trans_position}")
        
        transitions.append(transition)
        
        self.logger.debug(f"  Created silent transition: {transition.id}")
        
        # 3. Create outgoing place(s) P(i,y)
        outgoing_flows = self.diagram.get_outgoing_flows(element.id)
        
        for flow in outgoing_flows:
            place = self.petri_net.get_place(flow.id)
            if place:
                places.append(place)
                self.logger.debug(f"  Using pre-created place: {place.id}")
        
        # 4. Create arcs: P(x,i) -> t(i) -> P(i,y)
        # Arc: incoming places -> transition
        for flow in incoming_flows:
            arc1 = self.create_arc(flow.id, transition.id)
            arcs.append(arc1)
        
        # Arc: transition -> outgoing places
        for flow in outgoing_flows:
            arc2 = self.create_arc(transition.id, flow.id)
            arcs.append(arc2)
        
        self.logger.info(f"✅ Transformed Intermediate Event: {element.id} "
                        f"({len(incoming_flows)} in, 1 silent transition, {len(outgoing_flows)} out)")
        
        return {
            'places': places,
            'transitions': transitions,
            'arcs': arcs
        }