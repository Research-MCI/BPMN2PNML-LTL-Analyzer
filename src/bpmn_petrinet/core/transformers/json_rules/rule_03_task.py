"""
Rule #3: Task Transformer
Formula: P(x,t) -> t(t) -> P(t,y)

Transformasi:
- Get incoming place P(x,t) dari sequence flow
- Create transition t(t) dari task (dengan label)
- Create outgoing place P(t,y) dari sequence flow
- Connect: P(x,t) -> t(t) -> P(t,y)
- Transfer layout info dari BPMN graphics
"""
from typing import Dict, Any
import logging

from bpmn_petrinet.core.models.json_model import BPMNElement, Task
from bpmn_petrinet.core.models.petri_net_model import Place, Transition, Arc
from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer
from bpmn_petrinet.core.transformers.helpers import LayoutHelper


logger = logging.getLogger(__name__)


class TaskTransformer(BaseTransformer):
    """
    Transformer untuk Task (all types)
    Rule #3: Simple transformation with layout
    """
    
    def can_transform(self, element: BPMNElement) -> bool:
        """Check if element is Task"""
        return isinstance(element, Task)
    
    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform Task ke Petri Net
        
        P(x,t) -> t(t) -> P(t,y)
        
        Args:
            element: Task
        
        Returns:
            Dict dengan places, transitions, arcs
        """
        if not self.can_transform(element):
            raise ValueError(f"Cannot transform {element.__class__.__name__}")
        
        self.logger.info(f"Transforming Task: {element.id} - {element.name}")
        
        places = []
        transitions = []
        arcs = []
        
        # Extract graphics info dari BPMN element
        graphics = LayoutHelper.extract_bpmn_layout(element)
        
        # 1. Get incoming place P(x,t) - seharusnya sudah ada
        incoming_flows = self.diagram.get_incoming_flows(element.id)
        
        # 2. Create transition t(t) dengan LABEL (not silent)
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
        
        # 3. Create outgoing place(s) P(t,y)
        outgoing_flows = self.diagram.get_outgoing_flows(element.id)

        for flow in outgoing_flows:
            place = self.petri_net.get_place(flow.id)
            if place:
                places.append(place)
                self.logger.debug(f"  Using pre-created place: {place.id}")
        
        # 4. Create arcs: P(x,t) -> t(t) -> P(t,y)
        # Arc: incoming places -> transition
        for flow in incoming_flows:
            arc1 = self.create_arc(flow.id, transition.id)
            arcs.append(arc1)
        
        # Arc: transition -> outgoing places
        for flow in outgoing_flows:
            arc2 = self.create_arc(transition.id, flow.id)
            arcs.append(arc2)
        
        self.logger.info(f"✅ Transformed Task: {element.id} "
                        f"({len(incoming_flows)} in, 1 transition [labeled], {len(outgoing_flows)} out)")
        
        return {
            'places': places,
            'transitions': transitions,
            'arcs': arcs
        }