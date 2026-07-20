"""
Rule #8: Exclusive Decision Transformer (Diverging) - COMPLEX
Formula: P(x,D) -> t_choice_n[τ] -> P_chosen_n

Transformasi (COMPLEX):
- Get incoming place P(x,D)
- Create MULTIPLE SILENT transitions (1 per outgoing path)
- Each transition represents a choice
- Get outgoing places untuk each path (sudah pre-created)
- Connect: P(x,D) -> [t_choice_1[τ], t_choice_2[τ], ...] -> [P1, P2, ...]
- Transfer layout info dari BPMN graphics (gateway positioning)

⚠️ PENTING:
- Bukan 1 transition dengan multiple output
- Tapi MULTIPLE transitions (1 per choice)
- Semua transitions adalah SILENT (tau)
"""
from typing import Dict, Any
import logging

from bpmn_petrinet.core.models.json_model import BPMNElement, ExclusiveGateway, GatewayDirection
from bpmn_petrinet.core.models.petri_net_model import Place, Transition, Arc
from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer
from bpmn_petrinet.core.transformers.helpers.gateway_helper import GatewayHelper
from bpmn_petrinet.core.transformers.helpers import LayoutHelper


logger = logging.getLogger(__name__)


class ExclusiveDecisionTransformer(BaseTransformer):
    """
    Transformer untuk Exclusive Gateway (Diverging/Decision)
    Rule #8: COMPLEX transformation - multiple silent transitions with layout
    """
    
    def can_transform(self, element: BPMNElement) -> bool:
        """Check if element is Exclusive Gateway Diverging"""
        return (isinstance(element, ExclusiveGateway) and 
                element.direction == GatewayDirection.DIVERGING)
    
    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform Exclusive Decision ke Petri Net
        
        P(x,D) -> t_choice_n[τ] -> P_chosen_n
        
        ⚠️ COMPLEX: Buat multiple silent transitions (1 per choice)
        
        Args:
            element: ExclusiveGateway (Diverging)
        
        Returns:
            Dict dengan places, transitions, arcs
        """
        if not self.can_transform(element):
            raise ValueError(f"Cannot transform {element.__class__.__name__}")
        
        self.logger.info(f"Transforming Exclusive Decision (COMPLEX): {element.id}")
        
        # Extract graphics info dari BPMN element
        graphics = LayoutHelper.extract_bpmn_layout(element)
        
        # 1. Get incoming place
        incoming_flows = self.diagram.get_incoming_flows(element.id)
        
        if not incoming_flows:
            raise ValueError(f"Exclusive Decision {element.id} has no incoming flows!")
        
        incoming_flow = incoming_flows[0]
        incoming_place = self.petri_net.get_place(incoming_flow.id)
        
        if not incoming_place:
            raise ValueError(f"Incoming place {incoming_flow.id} not found!")
        
        # 2. Use GatewayHelper untuk create complex structure
        result = GatewayHelper.create_exclusive_decision_structure(
            self.petri_net,
            self.diagram,
            element,
            incoming_place
        )
        
        # 3. Apply layout info to transitions (if graphics available)
        if graphics:
            outgoing_flows = self.diagram.get_outgoing_flows(element.id)
            
            # Calculate positions for split branches
            if len(result['transitions']) > 1:
                split_positions = LayoutHelper.calculate_gateway_split_positions(
                    graphics['x'],
                    graphics['y'],
                    graphics['width'],
                    graphics['height'],
                    len(result['transitions'])
                )
                
                # Apply positions to each choice transition
                for idx, transition in enumerate(result['transitions']):
                    if idx < len(split_positions):
                        LayoutHelper.set_transition_layout(transition, split_positions[idx])
                        self.logger.debug(f"  Set choice transition {idx+1} position: {split_positions[idx]}")
            else:
                # Single transition - position at gateway center
                trans_position, trans_dimension = LayoutHelper.calculate_transition_position_center(
                    graphics['x'],
                    graphics['y'],
                    graphics['width'],
                    graphics['height']
                )
                if result['transitions']:
                    LayoutHelper.set_transition_layout(result['transitions'][0], trans_position, trans_dimension)
        
        self.logger.info(f"✅ Transformed Exclusive Decision: {element.id} "
                        f"({result['path_count']} choices, {len(result['transitions'])} silent transitions)")
        
        return result