"""
Petri Net Elements
Model untuk Place, Transition, dan Arc
"""
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Place:
    """Representasi Place dalam Petri Net"""
    id: str
    name: str = ""
    tokens: int = 0
    position: tuple = field(default_factory=lambda: (0, 0))  # (x, y) for graphics
    dimension: tuple = field(default_factory=lambda: (40, 40))  # (width, height)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def __post_init__(self):
        """Post initialization validation"""
        if not self.id:
            raise ValueError("Place ID cannot be empty")
        if self.tokens < 0:
            raise ValueError("Place tokens cannot be negative")
    
    def add_token(self, count: int = 1):
        """Add tokens to place"""
        self.tokens += count
    
    def remove_token(self, count: int = 1):
        """Remove tokens from place"""
        if self.tokens < count:
            raise ValueError(f"Cannot remove {count} tokens from place with {self.tokens} tokens")
        self.tokens -= count
    
    def has_token(self) -> bool:
        """Check if place has at least one token"""
        return self.tokens > 0
    
    def set_position(self, x: float, y: float):
        """Set place position for graphics"""
        self.position = (x, y)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for MongoDB storage"""
        return {
            "id": self.id,
            "name": self.name,
            "tokens": self.tokens,
            "position": self.position,
            "dimension": self.dimension,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat()
        }
    
    def __hash__(self):
        return hash(self.id)
    
    def __eq__(self, other):
        return isinstance(other, Place) and self.id == other.id
    
    def __repr__(self):
        token_str = f", tokens={self.tokens}" if self.tokens > 0 else ""
        return f"Place(id={self.id}, name={self.name}{token_str})"


@dataclass
class Transition:
    """Representasi Transition dalam Petri Net"""
    id: str
    name: str = ""
    label: Optional[str] = None  # Label untuk visible transition, None untuk silent
    is_silent: bool = False  # tau transitions (invisible)
    position: tuple = field(default_factory=lambda: (0, 0))
    dimension: tuple = field(default_factory=lambda: (40, 40))
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def __post_init__(self):
        """Post initialization validation"""
        if not self.id:
            raise ValueError("Transition ID cannot be empty")
        
        # If label is None, it's a silent transition
        if self.label is None:
            self.is_silent = True
    
    def make_silent(self):
        """Make this transition silent (tau)"""
        self.is_silent = True
        self.label = None
    
    def set_label(self, label: str):
        """Set transition label (makes it visible)"""
        self.label = label
        self.is_silent = False
    
    def set_position(self, x: float, y: float):
        """Set transition position for graphics"""
        self.position = (x, y)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for MongoDB storage"""
        return {
            "id": self.id,
            "name": self.name,
            "label": self.label,
            "is_silent": self.is_silent,
            "position": self.position,
            "dimension": self.dimension,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat()
        }
    
    def __hash__(self):
        return hash(self.id)
    
    def __eq__(self, other):
        return isinstance(other, Transition) and self.id == other.id
    
    def __repr__(self):
        label_str = f", label={self.label}" if self.label else " [τ]"
        return f"Transition(id={self.id}, name={self.name}{label_str})"


@dataclass
class Arc:
    """Representasi Arc dalam Petri Net"""
    source: str  # ID dari Place atau Transition
    target: str  # ID dari Place atau Transition
    weight: int = 1
    arc_type: str = "normal"  # normal, inhibitor, reset
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def __post_init__(self):
        """Post initialization validation"""
        if not self.source:
            raise ValueError("Arc source cannot be empty")
        if not self.target:
            raise ValueError("Arc target cannot be empty")
        if self.weight < 1:
            raise ValueError("Arc weight must be at least 1")
    
    def get_id(self) -> str:
        """Generate arc ID from source and target"""
        return f"{self.source}{self.target}"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for MongoDB storage"""
        return {
            "source": self.source,
            "target": self.target,
            "weight": self.weight,
            "arc_type": self.arc_type,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat()
        }
    
    def __repr__(self):
        weight_str = f", weight={self.weight}" if self.weight > 1 else ""
        return f"Arc({self.source}→{self.target}{weight_str})"