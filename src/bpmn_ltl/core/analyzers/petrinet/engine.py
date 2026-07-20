"""
LTL Analysis Engine

Main orchestrator for running all LTL analysis rules on a Petri Net
"""

from typing import List
from datetime import datetime
import logging
import uuid

from bpmn_ltl.core.models import PetriNet, AnalysisResult, ValidationError
from .rules import (
    LoopDeadlockRule,
    ResourceDeadlockRule,
    ImproperStructuringDeadlockRule,
    ConditionalLivelockRule
)

logger = logging.getLogger(__name__)


class LTLAnalysisEngine:
    """
    LTL Analysis Engine
    
    Orchestrates all LTL analysis rules to detect deadlocks and livelocks
    in Petri Nets.
    
    Features:
    - Runs all 4 LTL rules
    - Aggregates results
    - Generates comprehensive analysis report
    
    Example:
        >>> engine = LTLAnalysisEngine()
        >>> result = engine.analyze(petri_net)
        >>> print(result.summary)
    """
    
    def __init__(self):
        """Initialize analysis engine with all rules"""
        self.rules = [
            LoopDeadlockRule(),
            ResourceDeadlockRule(),
            ImproperStructuringDeadlockRule(),
            ConditionalLivelockRule()
        ]
        
        logger.info(f"LTL Analysis Engine initialized with {len(self.rules)} rules")
    
    def analyze(self, petri_net: PetriNet) -> AnalysisResult:
        """
        Analyze Petri Net for deadlocks and livelocks
        
        Args:
            petri_net: PetriNet object to analyze
        
        Returns:
            AnalysisResult object with all detected errors
        
        Example:
            >>> engine = LTLAnalysisEngine()
            >>> result = engine.analyze(petri_net)
            >>> if not result.is_safe:
            ...     print(f"Found {len(result.errors)} errors!")
        """
        analysis_id = str(uuid.uuid4())
        timestamp = datetime.now()
        
        logger.info(f"Starting LTL analysis [ID: {analysis_id}] on PetriNet: {petri_net.id}")
        
        # Validate PetriNet first
        is_valid, validation_errors = petri_net.validate()
        if not is_valid:
            logger.warning(f"PetriNet has structural issues: {validation_errors}")
        
        # Collect all errors from all rules
        all_errors: List[ValidationError] = []
        
        # Run each rule
        for rule in self.rules:
            logger.info(f"Running rule: {rule.rule_name}")
            
            try:
                errors = rule.analyze(petri_net)
                all_errors.extend(errors)
                
                if errors:
                    logger.warning(f"Rule '{rule.rule_name}' found {len(errors)} error(s)")
                else:
                    logger.info(f"Rule '{rule.rule_name}' passed (no errors)")
            
            except Exception as e:
                logger.error(f"Error running rule '{rule.rule_name}': {e}", exc_info=True)
                # Continue with other rules even if one fails
        
        # Create AnalysisResult
        result = AnalysisResult(
            analysis_id=analysis_id,
            timestamp=timestamp,
            petri_net_id=petri_net.id,
            errors=all_errors,
            metadata={
                "petri_net_name": petri_net.name,
                "petri_net_stats": petri_net.get_statistics(),
                "rules_executed": len(self.rules),
                "structural_valid": is_valid
            }
        )
        
        # Log summary
        logger.info(f"Analysis complete [ID: {analysis_id}]")
        logger.info(f"  Total errors: {len(all_errors)}")
        logger.info(f"  Deadlocks: {result.summary.get('deadlock_count', 0)}")
        logger.info(f"  Livelocks: {result.summary.get('livelock_count', 0)}")
        logger.info(f"  Is safe: {result.is_safe}")
        
        return result
    
    def analyze_with_specific_rules(self, petri_net: PetriNet, rule_names: List[str]) -> AnalysisResult:
        """
        Analyze with specific rules only
        
        Args:
            petri_net: PetriNet to analyze
            rule_names: List of rule names to run
        
        Returns:
            AnalysisResult with errors from specified rules only
        """
        analysis_id = str(uuid.uuid4())
        timestamp = datetime.now()
        
        logger.info(f"Starting selective analysis [ID: {analysis_id}] with rules: {rule_names}")
        
        all_errors: List[ValidationError] = []
        
        # Filter rules
        selected_rules = [r for r in self.rules if r.rule_name in rule_names]
        
        if not selected_rules:
            logger.warning(f"No matching rules found for: {rule_names}")
        
        # Run selected rules
        for rule in selected_rules:
            try:
                errors = rule.analyze(petri_net)
                all_errors.extend(errors)
                logger.info(f"Rule '{rule.rule_name}': {len(errors)} error(s)")
            except Exception as e:
                logger.error(f"Error running rule '{rule.rule_name}': {e}")
        
        result = AnalysisResult(
            analysis_id=analysis_id,
            timestamp=timestamp,
            petri_net_id=petri_net.id,
            errors=all_errors,
            metadata={
                "petri_net_name": petri_net.name,
                "rules_executed": len(selected_rules),
                "selected_rules": rule_names
            }
        )
        
        return result
    
    def get_available_rules(self) -> List[str]:
        """
        Get list of available rule names
        
        Returns:
            List of rule names
        """
        return [rule.rule_name for rule in self.rules]