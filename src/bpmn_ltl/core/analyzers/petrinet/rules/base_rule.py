"""
Base Rule Abstract Class

Defines interface for all LTL analysis rules
"""

from abc import ABC, abstractmethod
from typing import List
from bpmn_ltl.core.models import PetriNet, ValidationError


class BaseRule(ABC):
    """
    Abstract base class for LTL analysis rules
    
    All rules must implement:
    - analyze(): Main analysis logic
    - get_rule_name(): Rule identifier
    - get_formula(): LTL formula
    """
    
    def __init__(self):
        """Initialize rule"""
        self.rule_name = self.get_rule_name()
        self.formula = self.get_formula()
    
    @abstractmethod
    def analyze(self, petri_net: PetriNet) -> List[ValidationError]:
        """
        Analyze PetriNet and return list of validation errors
        
        Args:
            petri_net: PetriNet object to analyze
        
        Returns:
            List of ValidationError objects (empty if no errors)
        """
        pass
    
    @abstractmethod
    def get_rule_name(self) -> str:
        """
        Get rule name
        
        Returns:
            Rule name (e.g., "Loop Deadlock")
        """
        pass
    
    @abstractmethod
    def get_formula(self) -> str:
        """
        Get LTL formula for this rule
        
        Returns:
            LTL formula as string
        """
        pass
    
    def __repr__(self) -> str:
        return f"Rule[{self.rule_name}]"