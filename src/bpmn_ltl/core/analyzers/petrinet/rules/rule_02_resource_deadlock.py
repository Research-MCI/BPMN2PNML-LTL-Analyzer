"""
Rule 2: Resource Deadlock Detection

Formula: G(((ExclusiveDecision ∧ ¬F(ExclusiveMerge)) ∨ 
            (ParallelFork ∧ ¬F(ParallelJoin))) → F(deadlock))

Detects: 
- Gateway imbalance where splits are not properly closed with corresponding joins
- ExclusiveDecision (XOR Split) without matching ExclusiveMerge (XOR Join)
- ParallelFork (AND Split) without matching ParallelJoin (AND Join)

Concept:
Source deadlock occurs when the gateway structure is unbalanced, causing
structural errors where tokens cannot properly flow through the process.

Detection Strategy:
1. Count all gateway types (ExclusiveDecision, ExclusiveMerge, ParallelFork, ParallelJoin)
2.  Check if splits match with joins (balanced pairs)
3. Report imbalance as source deadlock

Author: Based on BPMN well-formedness principles
Date: 2025-11-27
"""

from typing import List, Dict, Tuple
import logging

from bpmn_ltl.core.models import PetriNet, ValidationError, ErrorType, ErrorSeverity, Transition
from .base_rule import BaseRule

logger = logging.getLogger(__name__)


class ResourceDeadlockRule(BaseRule):
    """
    Resource Deadlock Rule - Detects unbalanced gateway structures
    
    Checks for:
    1. ExclusiveDecision count vs ExclusiveMerge count
    2. ParallelFork count vs ParallelJoin count
    
    A well-formed BPMN should have:
    - Every XOR Split closed by XOR Join (balanced)
    - Every AND Fork closed by AND Join (balanced)
    
    Formula: G(((ExclusiveDecision ∧ ¬F(ExclusiveMerge)) ∨ 
                (ParallelFork ∧ ¬F(ParallelJoin))) → F(deadlock))
    """
    
    def get_rule_name(self) -> str:
        return "Resource Deadlock"
    
    def get_formula(self) -> str:
        return ("G(((ExclusiveDecision ∧ ¬F(ExclusiveMerge)) ∨ "
                "(ParallelFork ∧ ¬F(ParallelJoin))) → F(deadlock))")
    
    def analyze(self, petri_net: PetriNet) -> List[ValidationError]:
        """
        Analyze for source deadlock by checking gateway balance
        
        Detection steps:
        1.  Classify all silent transitions as gateways
        2. Count each gateway type
        3. Check for imbalance (splits > joins)
        4. Generate errors for imbalanced structures
        
        Args:
            petri_net: PetriNet to analyze
        
        Returns:
            List of ValidationError if source deadlock found
        """
        errors = []
        
        logger.info(f"Running {self.rule_name} analysis")
        
        # Step 1: Classify all gateways
        gateway_classification = self._classify_all_gateways(petri_net)
        
        # Step 2: Count each gateway type
        gateway_counts = self._count_gateway_types(gateway_classification)
        
        logger.info(f"Gateway counts: {gateway_counts}")
        
        # Step 3: Check for imbalance
        xor_imbalance = self._check_xor_balance(gateway_counts, gateway_classification, petri_net)
        and_imbalance = self._check_and_balance(gateway_counts, gateway_classification, petri_net)
        
        if xor_imbalance:
            errors.append(xor_imbalance)
        
        if and_imbalance:
            errors.append(and_imbalance)
        
        logger.info(f"{self.rule_name} found {len(errors)} error(s)")
        return errors
    
    def _classify_all_gateways(self, petri_net: PetriNet) -> Dict[str, str]:
        """
        Classify all silent transitions as gateway types
        
        Args:
            petri_net: PetriNet object
        
        Returns:
            Dict mapping transition ID to gateway type
        """
        gateway_classification = {}
        
        for transition in petri_net.transitions:
            if transition.is_silent:
                gateway_type = self._classify_gateway(transition, petri_net)
                if gateway_type not in ["Unknown", "IntermediateEvent"]:
                    gateway_classification[transition.id] = gateway_type
                    logger.debug(f"Classified {transition.id[:30]} as {gateway_type}")
        
        return gateway_classification
    
    def _classify_gateway(self, transition: Transition, petri_net: PetriNet) -> str:
        """
        Classify gateway type (reused from Rule 4 with same logic)
        
        Gateway types:
        - ExclusiveDecision: XOR Split (1 input, 1 output, has siblings from same place)
        - ExclusiveMerge: XOR Join (1 input, 1 output, has siblings to same place)
        - ParallelFork: AND Split (1 input, 2+ outputs)
        - ParallelJoin: AND Join (2+ inputs, 1 output)
        - IntermediateEvent: Single path (1 input, 1 output, no siblings)
        - Unknown: Other patterns
        
        Args:
            transition: Transition to classify
            petri_net: PetriNet object
        
        Returns:
            Gateway type string
        """
        inputs = petri_net.get_input_places(transition.id)
        outputs = petri_net.get_output_places(transition.id)
        
        num_inputs = len(inputs)
        num_outputs = len(outputs)
        
        trans_id_lower = transition.id.lower()
        
        # Check if this is XOR choice/merge transition
        is_xor_choice = "_to_" in trans_id_lower
        
        # Check for parallel keywords
        is_parallel = any(keyword in trans_id_lower for keyword in ["parallel", "and_", "_and", "fork", "join"])
        
        # === XOR DECISION/MERGE DETECTION ===
        if is_xor_choice and num_inputs == 1 and num_outputs == 1:
            # Get sibling transitions
            input_place = inputs[0]
            siblings_from_same_input = petri_net.get_output_transitions(input_place.id)
            
            output_place = outputs[0]
            siblings_to_same_output = petri_net.get_input_transitions(output_place.id)
            
            if len(siblings_from_same_input) >= 2:
                return "ExclusiveDecision"
            elif len(siblings_to_same_output) >= 2:
                return "ExclusiveMerge"
            else:
                return "IntermediateEvent"
        
        # === PARALLEL FORK ===
        elif num_inputs == 1 and num_outputs >= 2:
            if is_parallel:
                return "ParallelFork"
            else:
                return "ExclusiveDecision"
        
        # === PARALLEL JOIN ===
        elif num_inputs >= 2 and num_outputs == 1:
            if is_parallel:
                return "ParallelJoin"
            else:
                return "ExclusiveMerge"
        
        # === INTERMEDIATE EVENT ===
        elif num_inputs == 1 and num_outputs == 1:
            if not is_xor_choice:
                return "IntermediateEvent"
            else:
                return "ExclusiveDecision"
        
        else:
            return "Unknown"
    
    def _count_gateway_types(self, gateway_classification: Dict[str, str]) -> Dict[str, int]:
        """
        Count occurrences of each gateway type
        
        Args:
            gateway_classification: Dict mapping transition ID to gateway type
        
        Returns:
            Dict with counts for each gateway type
        """
        counts = {
            "ExclusiveDecision": 0,
            "ExclusiveMerge": 0,
            "ParallelFork": 0,
            "ParallelJoin": 0,
            "IntermediateEvent": 0,
            "Unknown": 0
        }
        
        for gateway_type in gateway_classification.values():
            if gateway_type in counts:
                counts[gateway_type] += 1
        
        return counts
    
    def _check_xor_balance(self, counts: Dict[str, int], 
                          classification: Dict[str, str], 
                          petri_net: PetriNet) -> ValidationError:
        """
        Check XOR gateway balance (ExclusiveDecision vs ExclusiveMerge)
        
        Args:
            counts: Gateway type counts
            classification: Gateway classification mapping
            petri_net: PetriNet object
        
        Returns:
            ValidationError if imbalance detected, None otherwise
        """
        xor_splits = counts["ExclusiveDecision"]
        xor_merges = counts["ExclusiveMerge"]
        
        if xor_splits > xor_merges:
            # Source deadlock: Missing XOR Merge
            missing_count = xor_splits - xor_merges
            
            logger.warning(f"XOR imbalance detected: {xor_splits} splits vs {xor_merges} merges (missing {missing_count})")
            
            # Find all XOR Decision transitions
            xor_decision_ids = [tid for tid, gtype in classification.items() if gtype == "ExclusiveDecision"]
            
            return self._generate_error(
                gateway_type="ExclusiveDecision",
                split_count=xor_splits,
                merge_count=xor_merges,
                missing_count=missing_count,
                affected_transitions=xor_decision_ids,
                petri_net=petri_net
            )
        
        elif xor_splits < xor_merges:
            # Warning: Orphaned XOR Merge (unusual but not critical)
            logger.warning(f"Orphaned XOR Merges detected: {xor_merges} merges vs {xor_splits} splits")
            # Could add warning here if needed
        
        return None
    
    def _check_and_balance(self, counts: Dict[str, int], 
                          classification: Dict[str, str], 
                          petri_net: PetriNet) -> ValidationError:
        """
        Check AND gateway balance (ParallelFork vs ParallelJoin)
        
        Args:
            counts: Gateway type counts
            classification: Gateway classification mapping
            petri_net: PetriNet object
        
        Returns:
            ValidationError if imbalance detected, None otherwise
        """
        and_forks = counts["ParallelFork"]
        and_joins = counts["ParallelJoin"]
        
        if and_forks > and_joins:
            # Source deadlock: Missing AND Join
            missing_count = and_forks - and_joins
            
            logger.warning(f"AND imbalance detected: {and_forks} forks vs {and_joins} joins (missing {missing_count})")
            
            # Find all Parallel Fork transitions
            and_fork_ids = [tid for tid, gtype in classification.items() if gtype == "ParallelFork"]
            
            return self._generate_error(
                gateway_type="ParallelFork",
                split_count=and_forks,
                merge_count=and_joins,
                missing_count=missing_count,
                affected_transitions=and_fork_ids,
                petri_net=petri_net
            )
        
        elif and_forks < and_joins:
            # Warning: Orphaned AND Join (unusual but not critical)
            logger.warning(f"Orphaned AND Joins detected: {and_joins} joins vs {and_forks} forks")
            # Could add warning here if needed
        
        return None
    
    def _generate_error(self, gateway_type: str, split_count: int, 
                       merge_count: int, missing_count: int,
                       affected_transitions: List[str],
                       petri_net: PetriNet) -> ValidationError:
        """
        Generate ValidationError for source deadlock
        
        Args:
            gateway_type: Type of gateway with imbalance
            split_count: Number of split gateways
            merge_count: Number of merge gateways
            missing_count: Number of missing merges
            affected_transitions: List of transition IDs involved
            petri_net: PetriNet object
        
        Returns:
            ValidationError object
        """
        # Determine merge type name
        if gateway_type == "ExclusiveDecision":
            merge_type = "ExclusiveMerge"
            element_name = "XOR Split without XOR Join"
        elif gateway_type == "ParallelFork":
            merge_type = "ParallelJoin"
            element_name = "AND Fork without AND Join"
        else:
            merge_type = "Unknown"
            element_name = f"{gateway_type} imbalance"
        
        # Generate description
        description = (f"Resource Deadlock terdeteksi: {gateway_type} tidak seimbang. "
                      f"Ditemukan {split_count} {gateway_type} tetapi hanya {merge_count} {merge_type}. "
                      f"Hilang {missing_count} {merge_type} untuk menutup jalur dengan benar.")
        
        # Collect affected elements (transitions and connected places)
        affected_elements = affected_transitions.copy()
        
        for trans_id in affected_transitions[:3]:  # Limit to first 3 for performance
            transition = petri_net.get_transition(trans_id)
            if transition:
                input_places = petri_net.get_input_places(trans_id)
                output_places = petri_net.get_output_places(trans_id)
                affected_elements.extend([p.id for p in input_places])
                affected_elements.extend([p.id for p in output_places])
        
        # Use first affected transition as element_id
        element_id = affected_transitions[0] if affected_transitions else "unknown"
        
        # Create ValidationError
        error = ValidationError(
            error_type=ErrorType.RESOURCE_DEADLOCK,
            description=description,
            element_type="gateway",
            element_name=element_name,
            element_id=element_id,
            diagram_id=f"ResourceDeadlock_{gateway_type}",
            affected_elements=list(set(affected_elements)),  # Remove duplicates
            rule_formula=self.formula,
            severity=ErrorSeverity.CRITICAL,  # Source deadlock is CRITICAL
            metadata={
                "gateway_type": gateway_type,
                "merge_type": merge_type,
                "split_count": split_count,
                "merge_count": merge_count,
                "missing_count": missing_count,
                "imbalance_ratio": f"{split_count}:{merge_count}",
                "affected_transition_count": len(affected_transitions)
            }
        )
        
        return error