"""
Base Transformer
Abstract base class untuk semua transformation rules
"""
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
import logging

from bpmn_petrinet.core.models.json_model import BPMNElement, BPMNDiagram, SequenceFlow
from bpmn_petrinet.core.models.petri_net_model import PetriNet, Place, Transition, Arc


logger = logging.getLogger(__name__)


class BaseTransformer(ABC):
    """
    Base class untuk semua BPMN → Petri Net transformers
    
    Setiap rule harus implement:
    - can_transform(): Check apakah element bisa ditransform
    - transform(): Lakukan transformasi
    """
    
    def __init__(self, diagram: BPMNDiagram, petri_net: PetriNet):
        self.diagram = diagram
        self.petri_net = petri_net
        self.logger = logging.getLogger(self.__class__.__name__)
    
    @abstractmethod
    def can_transform(self, element: BPMNElement) -> bool:
        """
        Check apakah transformer ini bisa handle element ini
        
        Args:
            element: BPMN element to check
        
        Returns:
            True jika bisa transform, False jika tidak
        """
        pass
    
    @abstractmethod
    def transform(self, element: BPMNElement) -> Dict[str, Any]:
        """
        Transform BPMN element ke Petri Net
        
        Args:
            element: BPMN element to transform
        
        Returns:
            Dictionary berisi:
            - places: List[Place] yang dibuat
            - transitions: List[Transition] yang dibuat
            - arcs: List[Arc] yang dibuat
            - metadata: Additional info
        """
        pass
    
    # ========================================================================
    # HELPER METHODS: Get Places/Flows
    # ========================================================================
    
    def get_incoming_place(self, element: BPMNElement) -> Optional[Place]:
        """
        Get incoming place dari element
        Incoming place = place dari sequence flow yang masuk
        
        Args:
            element: BPMN element
        
        Returns:
            Place jika ada, None jika tidak ada incoming
        """
        if not element.incoming:
            return None
        
        # Ambil flow pertama (seharusnya hanya 1 untuk non-gateway)
        flow_id = element.incoming[0]
        flow = self.diagram.get_flow(flow_id)
        
        if not flow:
            return None
        
        # Place ID = sequence flow ID
        place_id = flow.id
        return self.petri_net.get_place(place_id)
    
    def get_outgoing_places(self, element: BPMNElement) -> List[Place]:
        """
        Get semua outgoing places dari element
        
        Args:
            element: BPMN element
        
        Returns:
            List of Places
        """
        places = []
        
        for flow_id in element.outgoing:
            place = self.petri_net.get_place(flow_id)
            if place:
                places.append(place)
        
        return places
    
    # ========================================================================
    # HELPER METHODS: Create Petri Net Elements
    # ========================================================================
    
    def create_place_from_flow(self, flow: SequenceFlow) -> Place:
        """
        ✅ UPDATED: Create place dari sequence flow (atau get jika sudah ada)
        Naming: Place ID = Flow ID
        
        Args:
            flow: Sequence flow
        
        Returns:
            Place yang sudah ada atau baru dibuat
        """
        place_id = flow.id
        
        # ✅ Check if place already exists (pre-created)
        existing_place = self.petri_net.get_place(place_id)
        if existing_place:
            self.logger.debug(f"Using existing place: {place_id}")
            return existing_place
        
        # Create new place if not exists
        place_name = flow.name or f"p_{flow.id[:8]}"
        
        place = Place(
            id=place_id,
            name=place_name,
            tokens=0
        )
        
        self.petri_net.add_place(place)
        self.logger.debug(f"Created place: {place_id}")
        
        return place
    
    def create_transition(self, element: BPMNElement, suffix: str = "", 
                         is_silent: bool = False) -> Transition:
        """
        Create transition dari BPMN element
        
        Args:
            element: BPMN element
            suffix: Suffix untuk ID (untuk complex transformations)
            is_silent: Apakah transition ini silent (tau)
        
        Returns:
            Transition yang dibuat
        """
        trans_id = f"{element.id}{suffix}"
        
        # Silent transition tidak punya label
        if is_silent:
            trans_label = None
        else:
            trans_label = element.name or element.id[:8]
        
        transition = Transition(
            id=trans_id,
            label=trans_label
        )
        
        self.petri_net.add_transition(transition)
        self.logger.debug(f"Created transition: {trans_id} (silent={is_silent})")
        
        return transition
    
    def create_arc(self, source_id: str, target_id: str, weight: int = 1) -> Arc:
        """
        Create arc between place and transition
        
        Args:
            source_id: Source (Place or Transition ID)
            target_id: Target (Transition or Place ID)
            weight: Arc weight (default 1)
        
        Returns:
            Arc yang dibuat
        """
        # ✅ FIXED: Pass source, target, weight sebagai named parameters
        arc = self.petri_net.add_arc(
            source=source_id,
            target=target_id,
            weight=weight
        )
        
        self.logger.debug(f"Created arc: {source_id} → {target_id}")
        
        return arc