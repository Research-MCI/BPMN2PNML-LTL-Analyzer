"""
Analysis Results Module

Defines data structures for LTL analysis results
"""

from typing import List, Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class ErrorSeverity(Enum):
    """Error severity levels"""
    CRITICAL = "Critical"
    WARNING = "Warning"
    INFO = "Info"


class ErrorType(Enum):
    """Types of errors detected"""
    LOOP_DEADLOCK = "Loop Deadlock"
    RESOURCE_DEADLOCK = "Resource Deadlock"
    IMPROPER_STRUCTURING_DEADLOCK = "Improper Structuring Deadlock"
    CONDITIONAL_LIVELOCK = "Conditional Livelock"


@dataclass
class ValidationError:
    """
    Represents a single validation error found during analysis
    
    Attributes:
        error_type: Type of error (Loop Deadlock, Source Deadlock, etc.)
        description: Descriptive message (format: "Terjadi {error_type} pada {element_type} {element_name} dengan id {element_id}")
        element_type: Type of element ("gateway", "task", "place", "transition", "event")
        element_name: Name of the element (optional, can be None)
        element_id: Unique ID of the problematic element
        diagram_id: Reference ID for frontend navigation
        affected_elements: List of all element IDs involved in this error
        rule_formula: LTL formula that detected this error
        severity: Error severity (Critical, Warning, Info)
        metadata: Additional information
    
    Example:
        >>> error = ValidationError(
        ...     error_type=ErrorType.LOOP_DEADLOCK,
        ...      description="Terjadi Loop Deadlock pada gateway ExclusiveDecision dengan id gateway_XOR_split_01",
        ...     element_type="gateway",
        ...     element_name="ExclusiveDecision",
        ...     element_id="gateway_XOR_split_01",
        ...     diagram_id="LoopDeadlock3",
        ...     affected_elements=["gateway_XOR_split_01", "place_23", "transition_45"],
        ...     rule_formula="G(◊□(ExclusiveDecision) → □◊(ExclusiveMerge))",
        ...     severity=ErrorSeverity.CRITICAL
        ... )
    """
    error_type: ErrorType
    description: str
    element_type: str           # "gateway", "task", "place", "transition", "event"
    element_name: Optional[str]
    element_id: str
    diagram_id: str
    affected_elements: List[str] = field(default_factory=list)
    rule_formula: str = ""
    severity: ErrorSeverity = ErrorSeverity.CRITICAL
    metadata: Dict[str, any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "error_type": self.error_type.value,
            "description": self.description,
            "element_type": self.element_type,
            "element_name": self.element_name,
            "element_id": self.element_id,
            "diagram_id": self.diagram_id,
            "affected_elements": self.affected_elements,
            "rule_formula": self.rule_formula,
            "severity": self.severity.value,
            "metadata": self.metadata,
        }
    
    @staticmethod
    def generate_description(
        error_type: ErrorType,
        element_type: str,
        element_name: Optional[str],
        element_id: str
    ) -> str:
        """
        Generate standardized description
        
        Format: "Terjadi {error_type} pada {element_type} {element_name} dengan id {element_id}"
        """
        if element_name:
            return f"Terjadi {error_type.value} pada {element_type} {element_name} dengan id {element_id}"
        else:
            return f"Terjadi {error_type.value} pada {element_type} dengan id {element_id}"
    
    def __repr__(self) -> str:
        return f"ValidationError[{self.error_type.value}: {self.element_id}]"


@dataclass
class AnalysisResult:
    """
    Represents complete analysis result
    
    Attributes:
        analysis_id: Unique identifier for this analysis
        timestamp: When analysis was performed
        petri_net_id: ID of the analyzed Petri Net
        errors: List of all validation errors found
        summary: Summary statistics
        is_safe: True if no critical errors found
        metadata: Additional information
    
    Example:
        >>> result = AnalysisResult(
        ...     analysis_id="analysis_001",
        ...     petri_net_id="net_001",
        ...     errors=[error1, error2],
        ...      summary={"total_errors": 2, "deadlock_count": 1, "livelock_count": 1}
        ... )
    """
    analysis_id: str
    timestamp: datetime
    petri_net_id: str
    errors: List[ValidationError] = field(default_factory=list)
    summary: Dict[str, any] = field(default_factory=dict)
    is_safe: bool = True
    metadata: Dict[str, any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Auto-calculate summary and safety"""
        self._calculate_summary()
        self._check_safety()
    
    def _calculate_summary(self) -> None:
        """Calculate summary statistics"""
        deadlock_types = {
            ErrorType.LOOP_DEADLOCK,
            ErrorType.RESOURCE_DEADLOCK,
            ErrorType.IMPROPER_STRUCTURING_DEADLOCK
        }
        
        livelock_types = {
            ErrorType.CONDITIONAL_LIVELOCK
        }
        
        deadlock_count = len([e for e in self.errors if e.error_type in deadlock_types])
        livelock_count = len([e for e in self.errors if e.error_type in livelock_types])
        
        self.summary = {
            "total_errors": len(self.errors),
            "deadlock_count": deadlock_count,
            "livelock_count": livelock_count,
            "critical_errors": len([e for e in self.errors if e.severity == ErrorSeverity.CRITICAL]),
            "warnings": len([e for e in self.errors if e.severity == ErrorSeverity.WARNING]),
        }
    
    def _check_safety(self) -> None:
        """Check if Petri Net is safe (no critical errors)"""
        self.is_safe = all(e.severity != ErrorSeverity.CRITICAL for e in self.errors)
    
    def add_error(self, error: ValidationError) -> None:
        """Add an error to results"""
        self.errors.append(error)
        self._calculate_summary()
        self._check_safety()
    
    def get_errors_by_type(self, error_type: ErrorType) -> List[ValidationError]:
        """Get all errors of a specific type"""
        return [e for e in self.errors if e.error_type == error_type]
    
    def get_critical_errors(self) -> List[ValidationError]:
        """Get all critical errors"""
        return [e for e in self.errors if e.severity == ErrorSeverity.CRITICAL]
    
    def to_dict(self) -> Dict[str, any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "analysis_id": self.analysis_id,
            "timestamp": self.timestamp.isoformat(),
            "petri_net_id": self.petri_net_id,
            "status": "completed",
            "summary": self.summary,
            "is_safe": self.is_safe,
            "validations": [e.to_dict() for e in self.errors],
            "metadata": self.metadata,
        }
    
    def __repr__(self) -> str:
        return (f"AnalysisResult[{self.analysis_id}, "
                f"errors={len(self.errors)}, safe={self.is_safe}]")