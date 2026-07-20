"""
Petri Net Marking
Model untuk initial dan final marking
"""
from typing import Dict, Set
from dataclasses import dataclass, field


@dataclass
class Marking:
    """Representasi Marking dalam Petri Net"""
    places: Dict[str, int] = field(default_factory=dict)  # place_id -> token_count
    
    def add_marking(self, place_id: str, tokens: int = 1):
        """Add tokens to a place in marking"""
        if place_id in self.places:
            self.places[place_id] += tokens
        else:
            self.places[place_id] = tokens
    
    def remove_marking(self, place_id: str, tokens: int = 1):
        """Remove tokens from a place in marking"""
        if place_id not in self.places:
            raise ValueError(f"Place {place_id} not in marking")
        
        if self.places[place_id] < tokens:
            raise ValueError(f"Cannot remove {tokens} tokens from place with {self.places[place_id]} tokens")
        
        self.places[place_id] -= tokens
        if self.places[place_id] == 0:
            del self.places[place_id]
    
    def get_tokens(self, place_id: str) -> int:
        """Get token count for a place"""
        return self.places.get(place_id, 0)
    
    def has_tokens(self, place_id: str) -> bool:
        """Check if place has tokens"""
        return self.get_tokens(place_id) > 0
    
    def get_marked_places(self) -> Set[str]:
        """Get set of place IDs with tokens"""
        return set(self.places.keys())
    
    def is_empty(self) -> bool:
        """Check if marking is empty"""
        return len(self.places) == 0
    
    def to_dict(self) -> Dict[str, int]:
        """Convert to dictionary"""
        return self.places.copy()
    
    def __len__(self):
        """Number of marked places"""
        return len(self.places)
    
    def __contains__(self, place_id: str):
        """Check if place is marked"""
        return place_id in self.places
    
    def __repr__(self):
        if not self.places:
            return "Marking(empty)"
        marked = ", ".join([f"{pid}:{count}" for pid, count in self.places.items()])
        return f"Marking({marked})"