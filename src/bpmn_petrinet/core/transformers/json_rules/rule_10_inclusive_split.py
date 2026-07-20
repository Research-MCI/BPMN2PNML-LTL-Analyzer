"""
Rule #10: Inclusive Split Transformer (Diverging / OR-Split)
Formula:
  Normal : P(x,F) -> t(F)[τ] -> P(F,y1), P(F,y2), ...
  Bypass : t(F)[τ] -> P(h1), P(h2), ...   (incoming places dari matching Inclusive Join)

Perbedaan dari Rule #6 (Parallel Fork):
- Ditambahkan bypass arcs dari split transition langsung ke incoming places milik
  Inclusive Join yang bersesuaian, sehingga setiap path bisa "dilewati" tanpa
  mengeksekusi task di jalur tersebut.
"""
from collections import deque
from typing import Dict, Any, Optional
import logging

from bpmn_petrinet.core.models.json_model import BPMNElement, InclusiveGateway, GatewayDirection
from bpmn_petrinet.core.models.petri_net_model import Place, Transition, Arc
from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer
from bpmn_petrinet.core.transformers.helpers import LayoutHelper


logger = logging.getLogger(__name__)


class InclusiveSplitTransformer(BaseTransformer):
    """
    Transformer untuk Inclusive Gateway (Diverging / OR-Split)
    Rule #10: Parallel Fork + bypass arcs ke incoming places dari matching Inclusive Join
    """

    def can_transform(self, element: BPMNElement) -> bool:
        return (isinstance(element, InclusiveGateway) and
                element.direction == GatewayDirection.DIVERGING)

    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform Inclusive Split ke Petri Net.

        Args:
            element: InclusiveGateway (Diverging)

        Returns:
            Dict dengan places, transitions, arcs, fork_paths, bypass_arcs
        """
        if not self.can_transform(element):
            raise ValueError(f"Cannot transform {element.__class__.__name__}")

        self.logger.info(f"Transforming Inclusive Split (OR): {element.id}")

        places = []
        transitions = []
        arcs = []

        graphics = LayoutHelper.extract_bpmn_layout(element)

        # 1. Get incoming flows
        incoming_flows = self.diagram.get_incoming_flows(element.id)

        # 2. Create 1 silent transition t(F)[τ]
        transition = self.create_transition(element, is_silent=True)

        if graphics:
            trans_position, trans_dimension = LayoutHelper.calculate_transition_position_center(
                graphics['x'], graphics['y'], graphics['width'], graphics['height']
            )
            LayoutHelper.set_transition_layout(transition, trans_position, trans_dimension)
            self.logger.debug(f"  Set inclusive split transition position: {trans_position}")

        transitions.append(transition)
        self.logger.debug(f"  Created silent split transition: {transition.id}")

        # 3. Collect outgoing places (pre-created dari sequence flows)
        outgoing_flows = self.diagram.get_outgoing_flows(element.id)

        for flow in outgoing_flows:
            place = self.petri_net.get_place(flow.id)
            if place:
                places.append(place)
                self.logger.debug(f"  Using pre-created place: {place.id}")

        # 4. Normal arcs: incoming -> t(F) -> outgoing (sama seperti Rule 6)
        for flow in incoming_flows:
            arcs.append(self.create_arc(flow.id, transition.id))

        outgoing_ids = {flow.id for flow in outgoing_flows}
        for flow in outgoing_flows:
            arcs.append(self.create_arc(transition.id, flow.id))

        # 5. Bypass arcs: t(F) -> incoming places dari matching Inclusive Join
        bypass_count = 0
        inclusive_join = self._find_matching_inclusive_join(element)

        if inclusive_join:
            join_incoming_flows = self.diagram.get_incoming_flows(inclusive_join.id)
            for flow in join_incoming_flows:
                # Cabang pendek: flow yang sudah menjadi outgoing normal tidak perlu
                # bypass arc lagi (akan jadi arc t->flow duplikat). Lihat Fix_arc_duplikat.
                if flow.id in outgoing_ids:
                    continue
                arcs.append(self.create_arc(transition.id, flow.id))
                bypass_count += 1
                self.logger.debug(f"  Bypass arc: {transition.id} -> {flow.id}")
            self.logger.info(f"  Added {bypass_count} bypass arcs to join {inclusive_join.id}")
        else:
            self.logger.warning(
                f"  ⚠️  Matching Inclusive Join not found for {element.id}. "
                f"Falling back to Parallel Fork behavior (no bypass arcs)."
            )

        self.logger.info(
            f"✅ Transformed Inclusive Split: {element.id} "
            f"(1 in, 1 silent transition, {len(outgoing_flows)} out, {bypass_count} bypass)"
        )

        return {
            'places': places,
            'transitions': transitions,
            'arcs': arcs,
            'fork_paths': len(outgoing_flows),
            'bypass_arcs': bypass_count,
        }

    def _find_matching_inclusive_join(self, split_element: InclusiveGateway) -> Optional[InclusiveGateway]:
        """
        BFS dari split untuk menemukan InclusiveGateway Converging pertama.
        Semua jalur output dari well-formed inclusive split akan bertemu di satu join.
        """
        visited = set()
        queue = deque()

        for flow in self.diagram.get_outgoing_flows(split_element.id):
            target = self.diagram.get_target_element(flow.id)
            if target:
                queue.append(target.id)

        while queue:
            current_id = queue.popleft()
            if current_id in visited:
                continue
            visited.add(current_id)

            current = self.diagram.get_element(current_id)
            if current is None:
                continue

            if (isinstance(current, InclusiveGateway) and
                    current.direction == GatewayDirection.CONVERGING):
                return current

            for flow in self.diagram.get_outgoing_flows(current_id):
                target = self.diagram.get_target_element(flow.id)
                if target:
                    queue.append(target.id)

        return None
