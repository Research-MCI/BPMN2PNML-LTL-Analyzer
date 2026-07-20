"""
Marking Tracker

Tracks token movement and state space exploration for LTL analysis
"""

from typing import Set, List, Dict, Optional, Tuple
from collections import deque
import logging

from bpmn_ltl.core.models import PetriNet, Marking, Transition

logger = logging.getLogger(__name__)


class MarkingTracker:
    """
    Tracks state space (markings) during Petri Net analysis
    
    Features:
    - BFS/DFS state space exploration
    - Cycle detection
    - Reachability analysis
    - Transition firing sequence tracking
    
    Example:
        >>> tracker = MarkingTracker(petri_net)
        >>> reachable = tracker.get_reachable_markings()
        >>> has_cycle = tracker.detect_cycles()
    """
    
    def __init__(self, petri_net: PetriNet, max_depth: int = 1000):
        """
        Initialize marking tracker
        
        Args:
            petri_net: PetriNet to analyze
            max_depth: Maximum exploration depth (prevent infinite loops)
        """
        self.petri_net = petri_net
        self.max_depth = max_depth
        
        # State space
        self.visited_markings: Set[Marking] = set()
        self.marking_graph: Dict[int, List[int]] = {}  # hash(marking) -> [reachable marking hashes]
        
        # Analysis results
        self.has_deadlock = False
        self.deadlock_markings: List[Marking] = []
        self.cycles: List[List[Marking]] = []
    
    def explore_state_space(self, initial_marking: Optional[Marking] = None) -> Set[Marking]:
        """
        Explore all reachable markings from initial marking using BFS
        
        Args:
            initial_marking: Starting marking (uses petri_net.initial_marking if None)
        
        Returns:
            Set of all reachable markings
        """
        if initial_marking is None:
            initial_marking = self.petri_net.initial_marking
        
        if initial_marking is None:
            logger.warning("No initial marking provided")
            return set()
        
        self.visited_markings.clear()
        self.marking_graph.clear()
        
        queue = deque([initial_marking])
        self.visited_markings.add(initial_marking)
        
        depth = 0
        
        while queue and depth < self.max_depth:
            current_marking = queue.popleft()
            current_hash = hash(current_marking)
            
            # Get enabled transitions
            enabled = self._get_enabled_transitions(current_marking)
            
            # Check for deadlock (no enabled transitions and not final marking)
            if not enabled:
                if not self._is_final_marking(current_marking):
                    self.has_deadlock = True
                    self.deadlock_markings.append(current_marking)
            
            # Fire each enabled transition
            for transition in enabled:
                try:
                    new_marking = self._fire_transition(transition.id, current_marking)
                    new_hash = hash(new_marking)
                    
                    # Track graph edge
                    if current_hash not in self.marking_graph:
                        self.marking_graph[current_hash] = []
                    self.marking_graph[current_hash].append(new_hash)
                    
                    # Add to queue if not visited
                    if new_marking not in self.visited_markings:
                        self.visited_markings.add(new_marking)
                        queue.append(new_marking)
                    else:
                        # Cycle detected
                        logger.debug(f"Cycle detected at marking {new_marking}")
                
                except Exception as e:
                    logger.warning(f"Error firing transition {transition.id}: {e}")
            
            depth += 1
        
        if depth >= self.max_depth:
            logger.warning(f"State space exploration reached max depth {self.max_depth}")
        
        logger.info(f"Explored {len(self.visited_markings)} reachable markings")
        return self.visited_markings
    
    def detect_cycles(self) -> bool:
        """
        Detect cycles in marking graph (for livelock detection)
        
        Returns:
            True if cycles exist, False otherwise
        """
        if not self.marking_graph:
            self.explore_state_space()
        
        # Use DFS to detect cycles
        visited = set()
        rec_stack = set()
        
        def dfs(node: int) -> bool:
            visited.add(node)
            rec_stack.add(node)
            
            for neighbor in self.marking_graph.get(node, []):
                if neighbor not in visited:
                    if dfs(neighbor):
                        return True
                elif neighbor in rec_stack:
                    return True
            
            rec_stack.remove(node)
            return False
        
        for node in self.marking_graph.keys():
            if node not in visited:
                if dfs(node):
                    return True
        
        return False
    
    def is_marking_reachable(self, target_marking: Marking, from_marking: Optional[Marking] = None) -> bool:
        """
        Check if target marking is reachable from a given marking
        
        Args:
            target_marking: Target marking to reach
            from_marking: Starting marking (uses initial if None)
        
        Returns:
            True if reachable, False otherwise
        """
        reachable = self.explore_state_space(from_marking)
        return target_marking in reachable
    
    def _get_enabled_transitions(self, marking: Marking) -> List[Transition]:
        """Get all enabled transitions for a given marking"""
        enabled = []
        for transition in self.petri_net.transitions:
            if self.petri_net.is_transition_enabled(transition.id, marking):
                enabled.append(transition)
        return enabled
    
    def _fire_transition(self, transition_id: str, marking: Marking) -> Marking:
        """Fire a transition and return new marking"""
        return self.petri_net.fire_transition(transition_id, marking)
    
    def _is_final_marking(self, marking: Marking) -> bool:
        """Check if marking is a final marking"""
        if self.petri_net.final_marking:
            return marking == self.petri_net.final_marking
        
        # Heuristic: check if only end places have tokens
        marked_places = marking.marked_places()
        for place_id in marked_places:
            place = self.petri_net.get_place(place_id)
            if place and place.name and "end" in place.name.lower():
                continue
            # Has tokens in non-end place
            return False
        
        return len(marked_places) > 0
    
    def get_statistics(self) -> Dict:
        """Get state space exploration statistics"""
        return {
            "reachable_markings": len(self.visited_markings),
            "has_deadlock": self.has_deadlock,
            "deadlock_markings": len(self.deadlock_markings),
            "state_graph_size": len(self.marking_graph),
            "has_cycles": self.detect_cycles()
        }