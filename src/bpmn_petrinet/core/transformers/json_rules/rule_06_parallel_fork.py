"""
Rule #6: Parallel Fork Transformer (Diverging)
Formula: P(x,F) -> t(F)[τ] -> P(F,y1), P(F,y2), ...

Transformasi (SIMPLE):
- Get incoming place P(x,F) dari sequence flow
- Create 1 SILENT transition t(F)[τ]
- Create multiple outgoing places P(F,y1), P(F,y2), ...
- Connect: P(x,F) -> t(F) -> [P(F,y1), P(F,y2), ...]
- Transfer layout info dari BPMN graphics (gateway positioning)
"""
from typing import Dict, Any
import logging

from bpmn_petrinet.core.models.json_model import BPMNElement, ParallelGateway, GatewayDirection
from bpmn_petrinet.core.models.petri_net_model import Place, Transition, Arc
from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer
from bpmn_petrinet.core.transformers.helpers import LayoutHelper


logger = logging.getLogger(__name__)


class ParallelForkTransformer(BaseTransformer):
    """
    Transformer untuk Parallel Gateway (Diverging/Fork)
    Rule #6: Simple transformation - 1 transition, multiple output with layout
    """
    
    def can_transform(self, element: BPMNElement) -> bool:
        """Check if element is Parallel Gateway Diverging"""
        return (isinstance(element, ParallelGateway) and 
                element.direction == GatewayDirection.DIVERGING)
    
    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform Parallel Fork ke Petri Net
        
        P(x,F) -> t(F)[τ] -> P(F,y1), P(F,y2), ...
        
        Args:
            element: ParallelGateway (Diverging)
        
        Returns:
            Dict dengan places, transitions, arcs
        """
        if not self.can_transform(element):
            raise ValueError(f"Cannot transform {element.__class__.__name__}")
        
        self.logger.info(f"Transforming Parallel Fork: {element.id}")
        
        places = []
        transitions = []
        arcs = []
        
        # Extract graphics info dari BPMN element
        graphics = LayoutHelper.extract_bpmn_layout(element)
        
        # 1. Get incoming place P(x,F)
        incoming_flows = self.diagram.get_incoming_flows(element.id)
        
        # 2. Create 1 SILENT transition t(F)[τ]
        transition = self.create_transition(element, is_silent=True)
        
        # Set position untuk transition (at gateway center)
        if graphics:
            trans_position, trans_dimension = LayoutHelper.calculate_transition_position_center(
                graphics['x'],
                graphics['y'],
                graphics['width'],
                graphics['height']
            )
            LayoutHelper.set_transition_layout(transition, trans_position, trans_dimension)
            self.logger.debug(f"  Set parallel fork transition position: {trans_position}")
        
        transitions.append(transition)
        
        self.logger.debug(f"  Created silent fork transition: {transition.id}")
        
        # 3. Create multiple outgoing places
        outgoing_flows = self.diagram.get_outgoing_flows(element.id)
                
        for flow in outgoing_flows:
            place = self.petri_net.get_place(flow.id)
            if place:
                places.append(place)
                self.logger.debug(f"  Using pre-created place: {place.id}")
        
        # 4. Create arcs: P(x,F) -> t(F) -> [multiple places]
        
        # Arc: incoming place -> transition
        for flow in incoming_flows:
            arc1 = self.create_arc(flow.id, transition.id)
            arcs.append(arc1)
        
        # Arc: transition -> ALL outgoing places
        for flow in outgoing_flows:
            arc2 = self.create_arc(transition.id, flow.id)
            arcs.append(arc2)
        
        self.logger.info(f"✅ Transformed Parallel Fork: {element.id} "
                        f"(1 in, 1 silent transition, {len(outgoing_flows)} out [parallel])")
        
        return {
            'places': places,
            'transitions': transitions,
            'arcs': arcs,
            'fork_paths': len(outgoing_flows)
        }