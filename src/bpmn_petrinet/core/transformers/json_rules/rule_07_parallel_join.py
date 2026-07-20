"""
Rule #7: Parallel Join Transformer (Converging)
Formula: P(x1,J), P(x2,J), ... -> t(J)[τ] -> P(J,y)

Transformasi (SIMPLE):
- Get multiple incoming places P(x1,J), P(x2,J), ...
- Create 1 SILENT transition t(J)[τ]
- Create outgoing place P(J,y)
- Connect: [P(x1,J), P(x2,J), ...] -> t(J) -> P(J,y)
- Transfer layout info dari BPMN graphics (gateway positioning)
"""
from typing import Dict, Any
import logging

from bpmn_petrinet.core.models.json_model import BPMNElement, ParallelGateway, GatewayDirection
from bpmn_petrinet.core.models.petri_net_model import Place, Transition, Arc
from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer
from bpmn_petrinet.core.transformers.helpers import LayoutHelper


logger = logging.getLogger(__name__)


class ParallelJoinTransformer(BaseTransformer):
    """
    Transformer untuk Parallel Gateway (Converging/Join)
    Rule #7: Simple transformation - multiple input, 1 transition with layout
    """
    
    def can_transform(self, element: BPMNElement) -> bool:
        """Check if element is Parallel Gateway Converging"""
        return (isinstance(element, ParallelGateway) and 
                element.direction == GatewayDirection.CONVERGING)
    
    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform Parallel Join ke Petri Net
        
        P(x1,J), P(x2,J), ... -> t(J)[τ] -> P(J,y)
        
        Args:
            element: ParallelGateway (Converging)
        
        Returns:
            Dict dengan places, transitions, arcs
        """
        if not self.can_transform(element):
            raise ValueError(f"Cannot transform {element.__class__.__name__}")
        
        self.logger.info(f"Transforming Parallel Join: {element.id}")
        
        places = []
        transitions = []
        arcs = []
        
        # Extract graphics info dari BPMN element
        graphics = LayoutHelper.extract_bpmn_layout(element)
        
        # 1. Get multiple incoming places
        incoming_flows = self.diagram.get_incoming_flows(element.id)
        
        self.logger.debug(f"  Joining {len(incoming_flows)} parallel paths")
        
        # 2. Create 1 SILENT transition t(J)[τ]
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
            self.logger.debug(f"  Set parallel join transition position: {trans_position}")
        
        transitions.append(transition)
        
        self.logger.debug(f"  Created silent join transition: {transition.id}")
        
        # 3. Create outgoing place P(J,y)
        outgoing_flows = self.diagram.get_outgoing_flows(element.id)
        
        for flow in outgoing_flows:
            place = self.petri_net.get_place(flow.id)
            if place:
                places.append(place)
                self.logger.debug(f"  Using pre-created place: {place.id}")
        
        # 4. Create arcs: [multiple places] -> t(J) -> P(J,y)
        
        # Arc: ALL incoming places -> transition
        for flow in incoming_flows:
            arc1 = self.create_arc(flow.id, transition.id)
            arcs.append(arc1)
        
        # Arc: transition -> outgoing place
        for flow in outgoing_flows:
            arc2 = self.create_arc(transition.id, flow.id)
            arcs.append(arc2)
        
        self.logger.info(f"✅ Transformed Parallel Join: {element.id} "
                        f"({len(incoming_flows)} in [parallel], 1 silent transition, 1 out)")
        
        return {
            'places': places,
            'transitions': transitions,
            'arcs': arcs,
            'join_paths': len(incoming_flows)
        }