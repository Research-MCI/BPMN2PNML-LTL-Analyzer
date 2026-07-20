"""
Rule #11: Inclusive Join Transformer (Converging / OR-Join)
Formula: P(h1), P(h2), ..., P(hn) -> t(J)[τ] -> P(J,y)

Strukturnya identik dengan Rule #7 (Parallel Join).
Perbedaan semantik ada pada sumber token:
- Parallel Join: semua P(hi) menerima token dari task execution
- Inclusive Join: P(hi) bisa menerima token dari task execution ATAU
  dari bypass arc yang dibuat Rule #10 (Inclusive Split)

Join transition akan fire ketika semua incoming places memiliki token,
apapun sumber token tersebut.
"""
from typing import Dict, Any
import logging

from bpmn_petrinet.core.models.json_model import BPMNElement, InclusiveGateway, GatewayDirection
from bpmn_petrinet.core.models.petri_net_model import Place, Transition, Arc
from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer
from bpmn_petrinet.core.transformers.helpers import LayoutHelper


logger = logging.getLogger(__name__)


class InclusiveJoinTransformer(BaseTransformer):
    """
    Transformer untuk Inclusive Gateway (Converging / OR-Join)
    Rule #11: Identik dengan Parallel Join — menunggu semua incoming places memiliki token
    """

    def can_transform(self, element: BPMNElement) -> bool:
        return (isinstance(element, InclusiveGateway) and
                element.direction == GatewayDirection.CONVERGING)

    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform Inclusive Join ke Petri Net.

        Args:
            element: InclusiveGateway (Converging)

        Returns:
            Dict dengan places, transitions, arcs, join_paths
        """
        if not self.can_transform(element):
            raise ValueError(f"Cannot transform {element.__class__.__name__}")

        self.logger.info(f"Transforming Inclusive Join (OR): {element.id}")

        places = []
        transitions = []
        arcs = []

        graphics = LayoutHelper.extract_bpmn_layout(element)

        # 1. Get multiple incoming flows
        incoming_flows = self.diagram.get_incoming_flows(element.id)
        self.logger.debug(f"  Joining {len(incoming_flows)} inclusive paths")

        # 2. Create 1 silent transition t(J)[τ]
        transition = self.create_transition(element, is_silent=True)

        if graphics:
            trans_position, trans_dimension = LayoutHelper.calculate_transition_position_center(
                graphics['x'], graphics['y'], graphics['width'], graphics['height']
            )
            LayoutHelper.set_transition_layout(transition, trans_position, trans_dimension)
            self.logger.debug(f"  Set inclusive join transition position: {trans_position}")

        transitions.append(transition)
        self.logger.debug(f"  Created silent join transition: {transition.id}")

        # 3. Collect outgoing place P(J,y) (pre-created)
        outgoing_flows = self.diagram.get_outgoing_flows(element.id)

        for flow in outgoing_flows:
            place = self.petri_net.get_place(flow.id)
            if place:
                places.append(place)
                self.logger.debug(f"  Using pre-created place: {place.id}")

        # 4. Arcs: ALL incoming -> t(J) -> outgoing
        for flow in incoming_flows:
            arcs.append(self.create_arc(flow.id, transition.id))

        for flow in outgoing_flows:
            arcs.append(self.create_arc(transition.id, flow.id))

        self.logger.info(
            f"✅ Transformed Inclusive Join: {element.id} "
            f"({len(incoming_flows)} in [OR], 1 silent transition, 1 out)"
        )

        return {
            'places': places,
            'transitions': transitions,
            'arcs': arcs,
            'join_paths': len(incoming_flows),
        }
