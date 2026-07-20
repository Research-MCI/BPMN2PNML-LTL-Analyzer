"""
Petri Net Module

Main container for complete Petri Net structure
"""

from typing import List, Dict, Set, Optional, Tuple
from dataclasses import dataclass, field

from .elements import Place, Transition, Arc, ArcType
from .marking import Marking


@dataclass
class PetriNet:
    """
    Represents a complete Petri Net structure
    
    Attributes:
        id: Unique identifier for this Petri Net
        name: Human-readable name
        places: List of all places
        transitions: List of all transitions
        arcs: List of all arcs
        initial_marking: Initial token distribution
        final_marking: Final/target token distribution (optional)
        metadata: Additional metadata
    
    Example:
        >>> net = PetriNet(id="net_01", name="Simple Process")
        >>> net.add_place(Place(id="p1", tokens=1))
        >>> net.add_transition(Transition(id="t1", label="Task A"))
        >>> net.add_arc(Arc(id="a1", source="p1", target="t1"))
    """
    id: str
    name: Optional[str] = None
    places: List[Place] = field(default_factory=list)
    transitions: List[Transition] = field(default_factory=list)
    arcs: List[Arc] = field(default_factory=list)
    initial_marking: Optional[Marking] = None
    final_marking: Optional[Marking] = None
    metadata: Dict[str, any] = field(default_factory=dict)
    
    # Internal indexes (built on-demand)
    _place_index: Dict[str, Place] = field(default_factory=dict, init=False, repr=False)
    _transition_index: Dict[str, Transition] = field(default_factory=dict, init=False, repr=False)
    _arc_index: Dict[str, Arc] = field(default_factory=dict, init=False, repr=False)
    _index_built: bool = field(default=False, init=False, repr=False)
    
    def __post_init__(self):
        """Build indexes after initialization"""
        self._build_indexes()
    
    def _build_indexes(self) -> None:
        """Build internal indexes for fast lookup"""
        self._place_index = {p.id: p for p in self.places}
        self._transition_index = {t.id: t for t in self.transitions}
        self._arc_index = {a.id: a for a in self.arcs}
        self._index_built = True
    
    def _rebuild_indexes(self) -> None:
        """Rebuild indexes (call after modifications)"""
        self._build_indexes()
    
    # ==================== PLACE OPERATIONS ====================
    
    def add_place(self, place: Place) -> None:
        """Add a place to the Petri Net"""
        if place.id in self._place_index:
            raise ValueError(f"Place with id '{place.id}' already exists")
        self.places.append(place)
        self._place_index[place.id] = place
    
    def get_place(self, place_id: str) -> Optional[Place]:
        """Get place by ID"""
        return self._place_index.get(place_id)
    
    def remove_place(self, place_id: str) -> bool:
        """Remove place by ID (also removes connected arcs)"""
        place = self.get_place(place_id)
        if not place:
            return False
        
        # Remove connected arcs
        self.arcs = [a for a in self.arcs if a.source != place_id and a.target != place_id]
        
        # Remove place
        self.places.remove(place)
        self._rebuild_indexes()
        return True
    
    def find_places_by_name(self, name: str) -> List[Place]:
        """Find places by name (partial match)"""
        return [p for p in self.places if p.name and name.lower() in p.name.lower()]
    
    # ==================== TRANSITION OPERATIONS ====================
    
    def add_transition(self, transition: Transition) -> None:
        """Add a transition to the Petri Net"""
        if transition.id in self._transition_index:
            raise ValueError(f"Transition with id '{transition.id}' already exists")
        self.transitions.append(transition)
        self._transition_index[transition.id] = transition
    
    def get_transition(self, transition_id: str) -> Optional[Transition]:
        """Get transition by ID"""
        return self._transition_index.get(transition_id)
    
    def remove_transition(self, transition_id: str) -> bool:
        """Remove transition by ID (also removes connected arcs)"""
        transition = self.get_transition(transition_id)
        if not transition:
            return False
        
        # Remove connected arcs
        self.arcs = [a for a in self.arcs if a.source != transition_id and a.target != transition_id]
        
        # Remove transition
        self.transitions.remove(transition)
        self._rebuild_indexes()
        return True
    
    def get_silent_transitions(self) -> List[Transition]:
        """Get all silent transitions (τ)"""
        return [t for t in self.transitions if t.is_silent]
    
    def get_labeled_transitions(self) -> List[Transition]:
        """Get all labeled transitions (not silent)"""
        return [t for t in self.transitions if not t.is_silent]
    
    # ==================== ARC OPERATIONS ====================
    
    def add_arc(self, arc: Arc) -> None:
        """Add an arc to the Petri Net"""
        if arc.id in self._arc_index:
            raise ValueError(f"Arc with id '{arc.id}' already exists")
        
        # Validate source and target exist
        source_exists = arc.source in self._place_index or arc.source in self._transition_index
        target_exists = arc.target in self._place_index or arc.target in self._transition_index
        
        if not source_exists:
            raise ValueError(f"Arc source '{arc.source}' does not exist")
        if not target_exists:
            raise ValueError(f"Arc target '{arc.target}' does not exist")
        
        self.arcs.append(arc)
        self._arc_index[arc.id] = arc
    
    def get_arc(self, arc_id: str) -> Optional[Arc]:
        """Get arc by ID"""
        return self._arc_index.get(arc_id)
    
    def remove_arc(self, arc_id: str) -> bool:
        """Remove arc by ID"""
        arc = self.get_arc(arc_id)
        if not arc:
            return False
        self.arcs.remove(arc)
        self._rebuild_indexes()
        return True
    
    def get_incoming_arcs(self, element_id: str) -> List[Arc]:
        """Get all arcs pointing to an element"""
        return [a for a in self.arcs if a.target == element_id]
    
    def get_outgoing_arcs(self, element_id: str) -> List[Arc]:
        """Get all arcs originating from an element"""
        return [a for a in self.arcs if a.source == element_id]
    
    def get_input_places(self, transition_id: str) -> List[Place]:
        """Get all input places for a transition"""
        incoming = self.get_incoming_arcs(transition_id)
        place_ids = [a.source for a in incoming]
        return [self.get_place(pid) for pid in place_ids if self.get_place(pid)]
    
    def get_output_places(self, transition_id: str) -> List[Place]:
        """Get all output places for a transition"""
        outgoing = self.get_outgoing_arcs(transition_id)
        place_ids = [a.target for a in outgoing]
        return [self.get_place(pid) for pid in place_ids if self.get_place(pid)]
    
    def get_input_transitions(self, place_id: str) -> List[Transition]:
        """Get all transitions that produce tokens for a place"""
        incoming = self.get_incoming_arcs(place_id)
        transition_ids = [a.source for a in incoming]
        return [self.get_transition(tid) for tid in transition_ids if self.get_transition(tid)]
    
    def get_output_transitions(self, place_id: str) -> List[Transition]:
        """Get all transitions that consume tokens from a place"""
        outgoing = self.get_outgoing_arcs(place_id)
        transition_ids = [a.target for a in outgoing]
        return [self.get_transition(tid) for tid in transition_ids if self.get_transition(tid)]
    
    # ==================== MARKING OPERATIONS ====================
    
    def set_initial_marking(self, marking: Marking) -> None:
        """Set initial marking"""
        self.initial_marking = marking
    
    def set_final_marking(self, marking: Marking) -> None:
        """Set final marking"""
        self.final_marking = marking
    
    def get_current_marking(self) -> Marking:
        """Get current marking from places' token counts"""
        marking = Marking(name="current")
        for place in self.places:
            if place.tokens > 0:
                marking.set_tokens(place.id, place.tokens)
        return marking
    
    def apply_marking(self, marking: Marking) -> None:
        """Apply a marking to the Petri Net (set token counts)"""
        # Clear all tokens first
        for place in self.places:
            place.clear_tokens()
        
        # Apply new marking
        for place_id, count in marking.tokens.items():
            place = self.get_place(place_id)
            if place:
                place.tokens = count
    
    # ==================== TRANSITION FIRING ====================
    
    def is_transition_enabled(self, transition_id: str, marking: Optional[Marking] = None) -> bool:
        """
        Check if a transition is enabled (can fire)
        A transition is enabled if all input places have enough tokens
        """
        if marking is None:
            marking = self.get_current_marking()
        
        input_places = self.get_input_places(transition_id)
        for place in input_places:
            incoming_arcs = [a for a in self.arcs if a.source == place.id and a.target == transition_id]
            for arc in incoming_arcs:
                if not marking.has_tokens(place.id, arc.weight):
                    return False
        
        return True
    
    def fire_transition(self, transition_id: str, marking: Optional[Marking] = None) -> Marking:
        """
        Fire a transition (if enabled) and return new marking
        
        Returns:
            New marking after firing
        
        Raises:
            ValueError: If transition is not enabled
        """
        if marking is None:
            marking = self.get_current_marking()
        
        if not self.is_transition_enabled(transition_id, marking):
            raise ValueError(f"Transition '{transition_id}' is not enabled")
        
        new_marking = marking.copy()
        
        # Consume tokens from input places
        input_places = self.get_input_places(transition_id)
        for place in input_places:
            incoming_arcs = [a for a in self.arcs if a.source == place.id and a.target == transition_id]
            for arc in incoming_arcs:
                new_marking.remove_tokens(place.id, arc.weight)
        
        # Produce tokens to output places
        output_places = self.get_output_places(transition_id)
        for place in output_places:
            outgoing_arcs = [a for a in self.arcs if a.source == transition_id and a.target == place.id]
            for arc in outgoing_arcs:
                new_marking.add_tokens(place.id, arc.weight)
        
        return new_marking
    
    def get_enabled_transitions(self, marking: Optional[Marking] = None) -> List[Transition]:
        """Get all enabled transitions for a given marking"""
        if marking is None:
            marking = self.get_current_marking()
        
        return [t for t in self.transitions if self.is_transition_enabled(t.id, marking)]
    
    # ==================== VALIDATION ====================
    
    def validate(self) -> Tuple[bool, List[str]]:
        """
        Validate Petri Net structure
        
        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []
        
        # Check for places
        if not self.places:
            errors.append("Petri Net has no places")
        
        # Check for transitions
        if not self.transitions:
            errors.append("Petri Net has no transitions")
        
        # Check for duplicate IDs
        place_ids = [p.id for p in self.places]
        if len(place_ids) != len(set(place_ids)):
            errors.append("Duplicate place IDs found")
        
        transition_ids = [t.id for t in self.transitions]
        if len(transition_ids) != len(set(transition_ids)):
            errors.append("Duplicate transition IDs found")
        
        arc_ids = [a.id for a in self.arcs]
        if len(arc_ids) != len(set(arc_ids)):
            errors.append("Duplicate arc IDs found")
        
        # Check for dangling arcs
        all_element_ids = set(place_ids + transition_ids)
        for arc in self.arcs:
            if arc.source not in all_element_ids:
                errors.append(f"Arc '{arc.id}' has invalid source '{arc.source}'")
            if arc.target not in all_element_ids:
                errors.append(f"Arc '{arc.id}' has invalid target '{arc.target}'")
        
        # Check arc connections (place-transition-place pattern)
        for arc in self.arcs:
            source_is_place = arc.source in place_ids
            target_is_place = arc.target in place_ids
            
            # Arc must connect place to transition or transition to place
            if source_is_place == target_is_place:
                errors.append(f"Arc '{arc.id}' connects {arc.source} → {arc.target} (invalid pattern)")
        
        return (len(errors) == 0, errors)
    
    # ==================== STATISTICS ====================
    
    def get_statistics(self) -> Dict[str, any]:
        """Get Petri Net statistics"""
        return {
            "places": len(self.places),
            "transitions": len(self.transitions),
            "arcs": len(self.arcs),
            "silent_transitions": len(self.get_silent_transitions()),
            "labeled_transitions": len(self.get_labeled_transitions()),
            "total_tokens": sum(p.tokens for p in self.places),
            "marked_places": len([p for p in self.places if p.tokens > 0]),
        }
    
    # ==================== REPRESENTATION ====================
    
    def __repr__(self) -> str:
        name_str = f" ({self.name})" if self.name else ""
        stats = self.get_statistics()
        return (f"PetriNet[{self.id}{name_str}, "
                f"P={stats['places']}, T={stats['transitions']}, A={stats['arcs']}]")
    
    def __str__(self) -> str:
        return self.__repr__()