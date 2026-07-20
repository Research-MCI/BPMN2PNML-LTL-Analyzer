"""
Rule #5: Sub-Process Transformer
Formula: P(x,T) -> t_start -> Pt -> t_complete -> P(T,y)

Transformasi (COMPLEX):
- Get incoming place P(x,T) dari sequence flow
- Create transition t_start (start of subprocess)
- Create internal place Pt (subprocess internal state)
- Create transition t_complete (completion of subprocess)
- Create outgoing place P(T,y) dari sequence flow
- Connect: P(x,T) -> t_start -> Pt -> t_complete -> P(T,y)
- Transfer layout info dari BPMN graphics
"""
from typing import Dict, Any
import logging

from bpmn_petrinet.core.models.json_model import BPMNElement, SubProcess
from bpmn_petrinet.core.models.petri_net_model import Place, Transition, Arc
from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer
from bpmn_petrinet.core.transformers.helpers.naming_helper import NamingHelper
from bpmn_petrinet.core.transformers.helpers import LayoutHelper
from bpmn_petrinet.core.transformers.helpers.hierarchy_helper import HierarchyHelper


logger = logging.getLogger(__name__)


class SubProcessTransformer(BaseTransformer):
    """
    Transformer untuk Sub-Process / Call Activity
    Rule #5: Complex transformation with layout
    """
    
    def can_transform(self, element: BPMNElement) -> bool:
        """Check if element is SubProcess"""
        return isinstance(element, SubProcess)
    
    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform Sub-Process ke Petri Net
        
        P(x,T) -> t_start -> Pt -> t_complete -> P(T,y)
        
        Args:
            element: SubProcess
        
        Returns:
            Dict dengan places, transitions, arcs
        """
        if not self.can_transform(element):
            raise ValueError(f"Cannot transform {element.__class__.__name__}")
        
        self.logger.info(f"Transforming Sub-Process: {element.id} - {element.name}")
        
        places = []
        transitions = []
        arcs = []
        
        # Extract graphics info dari BPMN element
        graphics = LayoutHelper.extract_bpmn_layout(element)
        
        # 1. Get incoming place P(x,T)
        incoming_flows = self.diagram.get_incoming_flows(element.id)
        
        # 2. Create t_start transition
        start_trans_id = NamingHelper.get_subprocess_start_transition_id(element.id)
        start_transition = Transition(
            id=start_trans_id,
            label=f"{element.name}_start" if element.name else None
        )
        
        # Set position untuk start transition (left side of subprocess)
        if graphics:
            # Position at left edge of subprocess
            start_position = LayoutHelper.calculate_place_position_left(
                graphics['x'],
                graphics['y'],
                graphics['height']
            )
            LayoutHelper.set_transition_layout(start_transition, start_position)
            self.logger.debug(f"  Set start transition position: {start_position}")
        
        self.petri_net.add_transition(start_transition)
        transitions.append(start_transition)
        
        self.logger.debug(f"  Created start transition: {start_trans_id}")
        
        # 4. Create t_complete transition
        complete_trans_id = NamingHelper.get_subprocess_complete_transition_id(element.id)
        complete_transition = Transition(
            id=complete_trans_id,
            label=f"{element.name}_complete" if element.name else None
        )
        
        # Set position untuk complete transition (right side of subprocess)
        if graphics:
            complete_position = LayoutHelper.calculate_place_position_right(
                graphics['x'],
                graphics['y'],
                graphics['width'],
                graphics['height']
            )
            LayoutHelper.set_transition_layout(complete_transition, complete_position)
            self.logger.debug(f"  Set complete transition position: {complete_position}")
            
        self.petri_net.add_transition(complete_transition)
        transitions.append(complete_transition)
        
        self.logger.debug(f"  Created complete transition: {complete_trans_id}")
        
        # Try to integrate hierarchy
        has_hierarchy = HierarchyHelper.integrate_hierarchy(
            subprocess_element=element,
            petri_net=self.petri_net,
            t_start_id=start_trans_id,
            t_complete_id=complete_trans_id
        )
        
        internal_place_ref = None
        if not has_hierarchy:
            # 3. Create internal place Pt (Fallback)
            internal_place_id = NamingHelper.get_subprocess_internal_place_id(element.id)
            internal_place = Place(
                id=internal_place_id,
                name=f"Pt_{element.name[:8]}" if element.name else f"Pt_{element.id[:8]}",
                tokens=0
            )
            
            if graphics:
                internal_position = LayoutHelper.calculate_place_position_center(
                    graphics['x'],
                    graphics['y'],
                    graphics['width'],
                    graphics['height']
                )
                LayoutHelper.set_place_layout(internal_place, internal_position)
            
            self.petri_net.add_place(internal_place)
            places.append(internal_place)
            self.logger.debug(f"  Created internal place: {internal_place_id}")
            
            # Arc: t_start -> Pt
            arc2 = self.create_arc(start_transition.id, internal_place.id)
            arcs.append(arc2)
            
            # Arc: Pt -> t_complete
            arc3 = self.create_arc(internal_place.id, complete_transition.id)
            arcs.append(arc3)
            
            internal_place_ref = internal_place.id
        else:
            self.logger.info(f"  Successfully integrated hierarchy for {element.id}")
        
        # 5. Create outgoing place(s) P(T,y)
        outgoing_flows = self.diagram.get_outgoing_flows(element.id)
                
        for flow in outgoing_flows:
            place = self.petri_net.get_place(flow.id)
            if place:
                places.append(place)
                self.logger.debug(f"  Using pre-created place: {place.id}")
        
        # 6. Create arcs
        # Arc: incoming places -> t_start
        for flow in incoming_flows:
            arc1 = self.create_arc(flow.id, start_transition.id)
            arcs.append(arc1)
        
        # Arc: t_complete -> outgoing places
        for flow in outgoing_flows:
            arc4 = self.create_arc(complete_transition.id, flow.id)
            arcs.append(arc4)
        
        self.logger.info(f"✅ Transformed Sub-Process: {element.id} "
                        f"({len(incoming_flows)} in, 2 transitions, 1 internal place, {len(outgoing_flows)} out)")
        
        return {
            'places': places,
            'transitions': transitions,
            'arcs': arcs,
            'internal_place': internal_place_ref
        }