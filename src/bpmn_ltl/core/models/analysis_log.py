"""
Analysis Log Module

Defines logging schema for analysis process
"""

from typing import Dict, Optional, List
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class LogLevel(Enum):
    """Log levels"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass
class AnalysisLog:
    """
    Represents a single log entry during analysis
    
    Attributes:
        timestamp: When log was created
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        phase: Analysis phase ("parsing", "analysis", "rule_1", "rule_2", etc.)
        message: Log message
        details: Additional details
    
    Example:
        >>> log = AnalysisLog(
        ...     level=LogLevel.INFO,
        ...     phase="parsing",
        ...     message="PNML file parsed successfully",
        ...     details={"places": 10, "transitions": 8, "arcs": 20}
        ... )
    """
    timestamp: datetime
    level: LogLevel
    phase: str
    message: str
    details: Dict[str, any] = field(default_factory=dict)
    
    @staticmethod
    def create(level: LogLevel, phase: str, message: str, details: Optional[Dict] = None) -> "AnalysisLog":
        """Factory method to create log with current timestamp"""
        return AnalysisLog(
            timestamp=datetime.now(),
            level=level,
            phase=phase,
            message=message,
            details=details or {}
        )
    
    def to_dict(self) -> Dict[str, any]:
        """Convert to dictionary"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "level": self.level.value,
            "phase": self.phase,
            "message": self.message,
            "details": self.details,
        }
    
    def __repr__(self) -> str:
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] {self.level.value} [{self.phase}] {self.message}"


@dataclass
class AnalysisLogCollection:
    """
    Collection of analysis logs
    
    Attributes:
        analysis_id: Associated analysis ID
        logs: List of log entries
    """
    analysis_id: str
    logs: List[AnalysisLog] = field(default_factory=list)
    
    def add_log(self, log: AnalysisLog) -> None:
        """Add a log entry"""
        self.logs.append(log)
    
    def add(self, level: LogLevel, phase: str, message: str, details: Optional[Dict] = None) -> None:
        """Convenience method to add log"""
        log = AnalysisLog.create(level, phase, message, details)
        self.add_log(log)
    
    def get_logs_by_level(self, level: LogLevel) -> List[AnalysisLog]:
        """Get all logs of specific level"""
        return [log for log in self.logs if log.level == level]
    
    def get_logs_by_phase(self, phase: str) -> List[AnalysisLog]:
        """Get all logs for specific phase"""
        return [log for log in self.logs if log.phase == phase]
    
    def has_errors(self) -> bool:
        """Check if any ERROR or CRITICAL logs exist"""
        return any(log.level in [LogLevel.ERROR, LogLevel.CRITICAL] for log in self.logs)
    
    def to_dict(self) -> Dict[str, any]:
        """Convert to dictionary"""
        return {
            "analysis_id": self.analysis_id,
            "total_logs": len(self.logs),
            "has_errors": self.has_errors(),
            "logs": [log.to_dict() for log in self.logs],
        }
    
    def __repr__(self) -> str:
        return f"AnalysisLogCollection[{self.analysis_id}, logs={len(self.logs)}]"