"""
PNML Elements Module

Defines basic Petri Net elements:
- Place: Can hold tokens
- Transition: Transforms token distribution
- Arc: Connects places and transitions
"""

from typing import Optional, Dict, Any
from enum import Enum
from dataclasses import dataclass, field


class ArcType(Enum):
    """Arc types in Petri Net"""
    NORMAL = "normal"           # Standard arc (place → transition or transition → place)
    INHIBITOR = "inhibitor"     # Inhibitor arc (future use)
    RESET = "reset"             # Reset arc (future use)


@dataclass
class Place:
    """
    Represents a Place in Petri Net
    
    Attributes:
        id: Unique identifier for the place
        name: Human-readable name (optional)
        tokens: Number of tokens in this place (default: 0)
        metadata: Additional metadata (e.g., position, BPMN mapping)
    
    Example:
        >>> place = Place(id="place_01", name="Start", tokens=1)
        >>> place.add_tokens(2)
        >>> place.tokens
        3
    """
    id: str
    name: Optional[str] = None
    tokens: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def add_tokens(self, count: int = 1) -> None:
        """Add tokens to this place"""
        if count < 0:
            raise ValueError(f"Cannot add negative tokens: {count}")
        self.tokens += count
    
    def remove_tokens(self, count: int = 1) -> None:
        """Remove tokens from this place"""
        if count < 0:
            raise ValueError(f"Cannot remove negative tokens: {count}")
        if self.tokens < count:
            raise ValueError(f"Insufficient tokens: has {self.tokens}, trying to remove {count}")
        self.tokens -= count
    
    def has_tokens(self, count: int = 1) -> bool:
        """Check if place has at least 'count' tokens"""
        return self.tokens >= count
    
    def is_empty(self) -> bool:
        """Check if place has no tokens"""
        return self.tokens == 0
    
    def clear_tokens(self) -> None:
        """Remove all tokens from this place"""
        self.tokens = 0
    
    def __repr__(self) -> str:
        name_str = f" ({self.name})" if self.name else ""
        return f"Place[{self.id}{name_str}, tokens={self.tokens}]"
    
    def __str__(self) -> str:
        return self.__repr__()


@dataclass
class Transition:
    """
    Represents a Transition in Petri Net
    
    Attributes:
        id: Unique identifier for the transition
        label: Transition label (empty string for silent transitions τ)
        is_silent: True if this is a silent transition (τ)
        metadata: Additional metadata (e.g., position, BPMN mapping)
    
    Example:
        >>> transition = Transition(id="t_01", label="Task A")
        >>> transition.is_silent
        False
        
        >>> silent = Transition(id="t_02", label="", is_silent=True)
        >>> silent.is_silent
        True
    """
    id: str
    label: str = ""
    is_silent: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Auto-detect silent transitions based on label"""
        if not self.label or self.label.strip() == "":
            self.is_silent = True
    
    def set_label(self, label: str) -> None:
        """Set transition label"""
        self.label = label
        self.is_silent = (not label or label.strip() == "")
    
    def __repr__(self) -> str:
        if self.is_silent:
            return f"Transition[{self.id}, τ (silent)]"
        return f"Transition[{self.id}, label='{self.label}']"
    
    def __str__(self) -> str:
        return self.__repr__()


@dataclass
class Arc:
    """
    Represents an Arc (connection) in Petri Net
    
    Attributes:
        id: Unique identifier for the arc
        source: Source element ID (place or transition)
        target: Target element ID (transition or place)
        weight: Arc weight (default: 1, for future weighted nets)
        arc_type: Type of arc (NORMAL, INHIBITOR, RESET)
        metadata: Additional metadata
    
    Example:
        >>> arc = Arc(id="arc_01", source="place_01", target="transition_01")
        >>> arc.is_place_to_transition()
        True
    """
    id: str
    source: str
    target: str
    weight: int = 1
    arc_type: ArcType = ArcType.NORMAL
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Validate arc weight"""
        if self.weight <= 0:
            raise ValueError(f"Arc weight must be positive: {self.weight}")
    
    def is_place_to_transition(self) -> bool:
        """
        Check if this arc goes from Place to Transition
        (Assuming convention: places have 'place_' prefix, transitions have 't_' or 'transition_' prefix)
        """
        return self.source.startswith("place_") and (
            self.target.startswith("t_") or self.target.startswith("transition_")
        )
    
    def is_transition_to_place(self) -> bool:
        """Check if this arc goes from Transition to Place"""
        return (
            self.source.startswith("t_") or self.source.startswith("transition_")
        ) and self.target.startswith("place_")
    
    def reverse(self) -> "Arc":
        """Create a reversed arc (swap source and target)"""
        return Arc(
            id=f"{self.id}_reversed",
            source=self.target,
            target=self.source,
            weight=self.weight,
            arc_type=self.arc_type,
            metadata=self.metadata.copy()
        )
    
    def __repr__(self) -> str:
        weight_str = f", weight={self.weight}" if self.weight > 1 else ""
        return f"Arc[{self.id}: {self.source} → {self.target}{weight_str}]"
    
    def __str__(self) -> str:
        return self.__repr__()