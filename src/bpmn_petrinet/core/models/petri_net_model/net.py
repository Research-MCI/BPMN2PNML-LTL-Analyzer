"""
Petri Net
Kelas utama untuk Petri Net
"""
from typing import Dict, List, Set, Optional
from datetime import datetime

from .elements import Place, Transition, Arc
from .marking import Marking


class PetriNet:
    """Kelas utama untuk Petri Net"""
    
    def __init__(self, name: str = "PetriNet", source_bpmn_id: Optional[str] = None):
        self.id: Optional[str] = None  # MongoDB _id
        self.name = name
        self.source_bpmn_id = source_bpmn_id
        self.places: Dict[str, Place] = {}
        self.transitions: Dict[str, Transition] = {}
        self.arcs: List[Arc] = []
        self._arc_keys: Set[tuple] = set()  # (source, target, arc_type) — cegah arc duplikat
        self.initial_marking = Marking()
        self.final_marking = Marking()
        self.created_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()
    
    # ========== Place Operations ==========
    
    def add_place(self, place: Place) -> Place:
        """Tambah place ke Petri Net"""
        if place.id in self.places:
            raise ValueError(f"Place with ID {place.id} already exists")
        
        self.places[place.id] = place
        self.updated_at = datetime.utcnow()
        return place
    
    def create_place(self, place_id: str, name: str = "", tokens: int = 0, **kwargs) -> Place:
        """Create and add a new place"""
        place = Place(id=place_id, name=name, tokens=tokens, **kwargs)
        return self.add_place(place)
    
    def get_place(self, place_id: str) -> Optional[Place]:
        """Ambil place berdasarkan ID"""
        return self.places.get(place_id)
    
    def has_place(self, place_id: str) -> bool:
        """Check if place exists"""
        return place_id in self.places
    
    # ========== Transition Operations ==========
    
    def add_transition(self, transition: Transition) -> Transition:
        """Tambah transition ke Petri Net"""
        if transition.id in self.transitions:
            raise ValueError(f"Transition with ID {transition.id} already exists")
        
        self.transitions[transition.id] = transition
        self.updated_at = datetime.utcnow()
        return transition
    
    def create_transition(
        self,
        transition_id: str,
        name: str = "",
        label: Optional[str] = None,
        is_silent: bool = False,
        **kwargs
    ) -> Transition:
        """Create and add a new transition"""
        transition = Transition(
            id=transition_id,
            name=name,
            label=label,
            is_silent=is_silent,
            **kwargs
        )
        return self.add_transition(transition)
    
    def get_transition(self, transition_id: str) -> Optional[Transition]:
        """Ambil transition berdasarkan ID"""
        return self.transitions.get(transition_id)
    
    def has_transition(self, transition_id: str) -> bool:
        """Check if transition exists"""
        return transition_id in self.transitions
    
    # ========== Arc Operations ==========
    
    def add_arc(
        self,
        source: str,
        target: str,
        weight: int = 1,
        arc_type: str = "normal",
        metadata: Dict = None
    ) -> Arc:
        """Tambah arc antara place dan transition"""
        # Validate source and target exist
        if not (self.has_place(source) or self.has_transition(source)):
            raise ValueError(f"Arc source {source} does not exist")
        
        if not (self.has_place(target) or self.has_transition(target)):
            raise ValueError(f"Arc target {target} does not exist")
        
        # Validate arc type (place→transition or transition→place)
        source_is_place = self.has_place(source)
        target_is_place = self.has_place(target)
        
        if source_is_place == target_is_place:
            raise ValueError("Arc must connect place to transition or transition to place")

        # Idempotent: arc (source, target, arc_type) yang identik tidak digandakan.
        # Mencegah PNML ber-id arc kembar (mis. bypass OR-split menimpa outgoing normal,
        # lihat rule_10_inclusive_split) yang ditolak parser PNML hilir.
        key = (source, target, arc_type)
        if key in self._arc_keys:
            for existing in self.arcs:
                if (existing.source, existing.target, existing.arc_type) == key:
                    return existing

        arc = Arc(
            source=source,
            target=target,
            weight=weight,
            arc_type=arc_type,
            metadata=metadata or {}
        )
        self.arcs.append(arc)
        self._arc_keys.add(key)
        self.updated_at = datetime.utcnow()
        return arc
    
    def get_arcs_from(self, element_id: str) -> List[Arc]:
        """Get all arcs from an element"""
        return [arc for arc in self.arcs if arc.source == element_id]
    
    def get_arcs_to(self, element_id: str) -> List[Arc]:
        """Get all arcs to an element"""
        return [arc for arc in self.arcs if arc.target == element_id]
    
    # ========== Marking Operations ==========
    
    def set_initial_marking(self, place_id: str, tokens: int = 1):
        """Set place sebagai initial marking"""
        if not self.has_place(place_id):
            raise ValueError(f"Place {place_id} does not exist")
        
        self.initial_marking.add_marking(place_id, tokens)
        self.places[place_id].tokens = tokens
        self.updated_at = datetime.utcnow()
    
    def set_final_marking(self, place_id: str, tokens: int = 1):
        """Set place sebagai final marking"""
        if not self.has_place(place_id):
            raise ValueError(f"Place {place_id} does not exist")
        
        self.final_marking.add_marking(place_id, tokens)
        self.updated_at = datetime.utcnow()
    
    # ========== Query Operations ==========
    
    def get_input_places(self, transition_id: str) -> List[Place]:
        """Dapatkan input places untuk transition"""
        if not self.has_transition(transition_id):
            return []
        
        return [
            self.places[arc.source]
            for arc in self.arcs
            if arc.target == transition_id and arc.source in self.places
        ]
    
    def get_output_places(self, transition_id: str) -> List[Place]:
        """Dapatkan output places untuk transition"""
        if not self.has_transition(transition_id):
            return []
        
        return [
            self.places[arc.target]
            for arc in self.arcs
            if arc.source == transition_id and arc.target in self.places
        ]
    
    def get_input_transitions(self, place_id: str) -> List[Transition]:
        """Dapatkan input transitions untuk place"""
        if not self.has_place(place_id):
            return []
        
        return [
            self.transitions[arc.source]
            for arc in self.arcs
            if arc.target == place_id and arc.source in self.transitions
        ]
    
    def get_output_transitions(self, place_id: str) -> List[Transition]:
        """Dapatkan output transitions untuk place"""
        if not self.has_place(place_id):
            return []
        
        return [
            self.transitions[arc.target]
            for arc in self.arcs
            if arc.source == place_id and arc.target in self.transitions
        ]
    
    # ========== Statistics ==========
    
    def get_connectivity_report(self) -> Dict:
        """
        Laporan konektivitas — jaring pengaman untuk mendeteksi konversi tak lengkap.

        Pada input yang benar (mis. camelCase), net harus tersambung penuh
        (semua angka 0). Node yang tidak tersambung biasanya menandakan input
        malformed (mis. key casing salah dari parser eksternal) yang membuat
        sebagian flow tidak terbaca -> arc tidak terbentuk.

        Definisi:
          - isolated place/transition  : tidak punya arc sama sekali.
          - half_connected_transition  : transition yang hanya punya input ATAU
                                          hanya output (di net yang benar setiap
                                          transition punya keduanya).

        Returns:
            Dict dengan jumlah node bermasalah + flag is_fully_connected.
        """
        sources = {arc.source for arc in self.arcs}
        targets = {arc.target for arc in self.arcs}
        connected = sources | targets

        isolated_places = [pid for pid in self.places if pid not in connected]
        isolated_transitions = [tid for tid in self.transitions if tid not in connected]
        half_connected_transitions = [
            tid for tid in self.transitions
            if (tid in sources) != (tid in targets)
        ]

        return {
            "isolated_places": len(isolated_places),
            "isolated_transitions": len(isolated_transitions),
            "half_connected_transitions": len(half_connected_transitions),
            "is_fully_connected": not isolated_places and not isolated_transitions,
        }

    def get_statistics(self) -> Dict:
        """Get Petri Net statistics"""
        silent_transitions = sum(1 for t in self.transitions.values() if t.is_silent)
        
        return {
            "place_count": len(self.places),
            "transition_count": len(self.transitions),
            "arc_count": len(self.arcs),
            "silent_transition_count": silent_transitions,
            "initial_marking_size": len(self.initial_marking),
            "final_marking_size": len(self.final_marking),
            "total_tokens": sum(p.tokens for p in self.places.values())
        }
    
    # ========== Serialization ==========
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for MongoDB storage"""
        return {
            "_id": self.id,
            "name": self.name,
            "source_bpmn_id": self.source_bpmn_id,
            "places": [place.to_dict() for place in self.places.values()],
            "transitions": [trans.to_dict() for trans in self.transitions.values()],
            "arcs": [arc.to_dict() for arc in self.arcs],
            "initial_marking": self.initial_marking.to_dict(),
            "final_marking": self.final_marking.to_dict(),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "statistics": self.get_statistics()
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'PetriNet':
        """Create PetriNet from dictionary (MongoDB document)"""
        petri_net = cls(
            name=data.get("name", "PetriNet"),
            source_bpmn_id=data.get("source_bpmn_id")
        )
        petri_net.id = data.get("_id")
        
        # Restore places
        for place_data in data.get("places", []):
            place = Place(
                id=place_data["id"],
                name=place_data.get("name", ""),
                tokens=place_data.get("tokens", 0),
                position=tuple(place_data.get("position", (0, 0))),
                dimension=tuple(place_data.get("dimension", (40, 40))),
                metadata=place_data.get("metadata", {})
            )
            petri_net.places[place.id] = place
        
        # Restore transitions
        for trans_data in data.get("transitions", []):
            transition = Transition(
                id=trans_data["id"],
                name=trans_data.get("name", ""),
                label=trans_data.get("label"),
                is_silent=trans_data.get("is_silent", False),
                position=tuple(trans_data.get("position", (0, 0))),
                dimension=tuple(trans_data.get("dimension", (40, 40))),
                metadata=trans_data.get("metadata", {})
            )
            petri_net.transitions[transition.id] = transition
        
        # Restore arcs
        for arc_data in data.get("arcs", []):
            arc = Arc(
                source=arc_data["source"],
                target=arc_data["target"],
                weight=arc_data.get("weight", 1),
                arc_type=arc_data.get("arc_type", "normal"),
                metadata=arc_data.get("metadata", {})
            )
            petri_net.arcs.append(arc)
        
        # Restore markings
        initial_marking_data = data.get("initial_marking", {})
        for place_id, tokens in initial_marking_data.items():
            petri_net.initial_marking.add_marking(place_id, tokens)
        
        final_marking_data = data.get("final_marking", {})
        for place_id, tokens in final_marking_data.items():
            petri_net.final_marking.add_marking(place_id, tokens)
        
        return petri_net
    
    def __repr__(self):
        return (
            f"PetriNet(name={self.name}, "
            f"places={len(self.places)}, "
            f"transitions={len(self.transitions)}, "
            f"arcs={len(self.arcs)})"
        )