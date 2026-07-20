"""
Marking Module

Defines token distribution (state) in Petri Net
"""

from typing import Dict, Set, Optional
from dataclasses import dataclass, field


@dataclass
class Marking:
    """
    Represents a Marking (token distribution) in Petri Net
    
    A marking defines the current state of the Petri Net by specifying
    how many tokens are in each place. 
    
    Attributes:
        tokens: Dictionary mapping place_id to token count
        name: Optional name for this marking (e.g., "Initial", "Final")
    
    Example:
        >>> marking = Marking()
        >>> marking.set_tokens("place_01", 1)
        >>> marking.set_tokens("place_02", 2)
        >>> marking.get_tokens("place_01")
        1
        >>> marking.total_tokens()
        3
    """
    tokens: Dict[str, int] = field(default_factory=dict)
    name: Optional[str] = None
    
    def set_tokens(self, place_id: str, count: int) -> None:
        """Set token count for a place"""
        if count < 0:
            raise ValueError(f"Token count cannot be negative: {count}")
        if count == 0:
            self.tokens.pop(place_id, None)  # Remove place if zero tokens
        else:
            self.tokens[place_id] = count
    
    def get_tokens(self, place_id: str) -> int:
        """Get token count for a place (returns 0 if not present)"""
        return self.tokens.get(place_id, 0)
    
    def add_tokens(self, place_id: str, count: int = 1) -> None:
        """Add tokens to a place"""
        current = self.get_tokens(place_id)
        self.set_tokens(place_id, current + count)
    
    def remove_tokens(self, place_id: str, count: int = 1) -> None:
        """Remove tokens from a place"""
        current = self.get_tokens(place_id)
        if current < count:
            raise ValueError(f"Cannot remove {count} tokens from {place_id} (has {current})")
        self.set_tokens(place_id, current - count)
    
    def has_tokens(self, place_id: str, count: int = 1) -> bool:
        """Check if place has at least 'count' tokens"""
        return self.get_tokens(place_id) >= count
    
    def total_tokens(self) -> int:
        """Get total number of tokens in this marking"""
        return sum(self.tokens.values())
    
    def marked_places(self) -> Set[str]:
        """Get set of all places with tokens"""
        return set(self.tokens.keys())
    
    def is_empty(self) -> bool:
        """Check if marking has no tokens anywhere"""
        return len(self.tokens) == 0
    
    def copy(self) -> "Marking":
        """Create a deep copy of this marking"""
        return Marking(
            tokens=self.tokens.copy(),
            name=self.name
        )
    
    def clear(self) -> None:
        """Remove all tokens from all places"""
        self.tokens.clear()
    
    def __eq__(self, other: object) -> bool:
        """Check if two markings are equal"""
        if not isinstance(other, Marking):
            return False
        return self.tokens == other.tokens
    
    def __hash__(self) -> int:
        """Make marking hashable (for use in sets/dicts)"""
        return hash(tuple(sorted(self.tokens.items())))
    
    def __repr__(self) -> str:
        name_str = f" ({self.name})" if self.name else ""
        if not self.tokens:
            return f"Marking{name_str}[empty]"
        tokens_str = ", ".join(f"{pid}:{count}" for pid, count in sorted(self.tokens.items()))
        return f"Marking{name_str}[{tokens_str}]"
    
    def __str__(self) -> str:
        return self.__repr__()