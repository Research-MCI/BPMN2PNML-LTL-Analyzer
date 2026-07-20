"""
Rule #9: Exclusive Merge Transformer (Converging) - COMPLEX
Formula: P_choosing_n -> t_chosen_n[τ] -> P(M,y)

Transformasi (COMPLEX):
- Get multiple incoming places (sudah pre-created)
- Create MULTIPLE SILENT transitions (1 per incoming path)
- Each transition represents a merge from one path
- Get 1 outgoing place (sudah pre-created)
- Connect: [P1, P2, ...] -> [t_merge_1[τ], t_merge_2[τ], ...] -> P(M,y)
- Transfer layout info dari BPMN graphics (gateway positioning)

⚠️ PENTING:
- Bukan multiple places -> 1 transition
- Tapi MULTIPLE transitions (1 per incoming path)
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


class ExclusiveMergeTransformer(BaseTransformer):
    """
    Transformer untuk Exclusive Gateway (Converging/Merge)
    Rule #9: COMPLEX transformation - multiple silent transitions with layout
    """
    
    def can_transform(self, element: BPMNElement) -> bool:
        """Check if element is Exclusive Gateway Converging"""
        return (isinstance(element, ExclusiveGateway) and 
                element.direction == GatewayDirection.CONVERGING)
    
    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform Exclusive Merge ke Petri Net
        
        P_choosing_n -> t_chosen_n[τ] -> P(M,y)
        
        ⚠️ COMPLEX: Buat multiple silent transitions (1 per incoming path)
        
        Args:
            element: ExclusiveGateway (Converging)
        
        Returns:
            Dict dengan places, transitions, arcs
        """
        if not self.can_transform(element):
            raise ValueError(f"Cannot transform {element.__class__.__name__}")
        
        self.logger.info(f"Transforming Exclusive Merge (COMPLEX): {element.id}")
        
        # Extract graphics info dari BPMN element
        graphics = LayoutHelper.extract_bpmn_layout(element)
        
        # 1. Get outgoing place (harus sudah pre-created)
        outgoing_flows = self.diagram.get_outgoing_flows(element.id)
        
        if not outgoing_flows:
            raise ValueError(f"Exclusive Merge {element.id} has no outgoing flows!")
        
        outgoing_flow = outgoing_flows[0]
        outgoing_place = self.petri_net.get_place(outgoing_flow.id)
        
        if not outgoing_place:
            raise ValueError(f"Outgoing place {outgoing_flow.id} not found!")
        
        # 2. Use GatewayHelper untuk create complex structure
        result = GatewayHelper.create_exclusive_merge_structure(
            self.petri_net,
            self.diagram,
            element,
            outgoing_place
        )
        
        # 3. Apply layout info to transitions (if graphics available)
        if graphics:
            incoming_flows = self.diagram.get_incoming_flows(element.id)
            
            # Calculate positions for join branches
            if len(result['transitions']) > 1:
                join_positions = LayoutHelper.calculate_gateway_join_positions(
                    graphics['x'],
                    graphics['y'],
                    graphics['width'],
                    graphics['height'],
                    len(result['transitions'])
                )
                
                # Apply positions to each merge transition
                for idx, transition in enumerate(result['transitions']):
                    if idx < len(join_positions):
                        LayoutHelper.set_transition_layout(transition, join_positions[idx])
                        self.logger.debug(f"  Set merge transition {idx+1} position: {join_positions[idx]}")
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
        
        self.logger.info(f"✅ Transformed Exclusive Merge: {element.id} "
                        f"({result['path_count']} merge paths, {len(result['transitions'])} silent transitions)")
        
        return result