"""
Rule 4: Conditional Livelock Detection (UPDATED v4 - COMPLETE)

Formula: G(((12 gateway combinations)) → F(¬Final))

Detects: 
- Gateway connected directly to another gateway
- No task/event between them (only place in between)
- 12 problematic combinations that can cause livelock

Updates in v4:
- Enhanced description with detailed pattern explanation
- Added _get_pattern_explanation() helper method
- Description now includes specific problematic behavior explanation
- Consistent with Rule 1-3 detailed description format

Updates in v3:
- Fixed XOR Decision/Merge detection using sibling transitions
- Fixed direct connection check using place IDs (not objects)
- All 8 test datasets now pass correctly

Author: Updated based on 8 test datasets + detailed description requirements
Date: 2025-11-30
Version: 4
"""

from typing import List, Set, Tuple, Dict
import logging

from bpmn_ltl.core.models import PetriNet, ValidationError, ErrorType, ErrorSeverity, Transition, Place
from .base_rule import BaseRule
from ..marking_tracker import MarkingTracker

logger = logging.getLogger(__name__)


class ConditionalLivelockRule(BaseRule):
    """
    Conditional Livelock Rule (UPDATED v4 - DETAILED DESCRIPTIONS)
    
    Detects situations where:
    - Gateway connected directly to another gateway
    - No activities (tasks/events) between gateways
    - Only places connect them (no labeled transitions)
    
    Problematic patterns (12 combinations):
    1.  ParallelFork → ParallelFork
    2.  ParallelFork → ExclusiveDecision
    3.  ParallelJoin → ParallelFork
    4.  ParallelJoin → ParallelJoin
    5.  ParallelJoin → ExclusiveDecision
    6.  ParallelJoin → ExclusiveMerge
    7.  ExclusiveDecision → ParallelFork
    8.  ExclusiveDecision → ExclusiveDecision
    9.  ExclusiveMerge → ParallelFork
    10. ExclusiveMerge → ParallelJoin
    11. ExclusiveMerge → ExclusiveDecision
    12. ExclusiveMerge → ExclusiveMerge
    
    Detection Method:
    - Two silent transitions connected with only place(s) between them
    - Proper gateway classification using PetriNet structure analysis
    - Check for sibling transitions (XOR Decision/Merge detection)
    
    Updates in v4:
    - Enhanced error descriptions with pattern-specific explanations
    - Better integration with frontend error display
    - Consistent detailed format across all rules
    
    Formula: G(((12 combinations)) → F(¬Final))
    """
    
    def get_rule_name(self) -> str:
        return "Conditional Livelock"
    
    def get_formula(self) -> str:
        return ("G(((ParallelFork ∧ ParallelFork) ∨ (ParallelFork ∧ ExclusiveDecision) ∨ "
                "(ParallelJoin ∧ ParallelFork) ∨ (ParallelJoin ∧ ParallelJoin) ∨ "
                "(ParallelJoin ∧ ExclusiveDecision) ∨ (ParallelJoin ∧ ExclusiveMerge) ∨ "
                "(ExclusiveDecision ∧ ParallelFork) ∨ (ExclusiveDecision ∧ ExclusiveDecision) ∨ "
                "(ExclusiveMerge ∧ ParallelFork) ∨ (ExclusiveMerge ∧ ParallelJoin) ∨ "
                "(ExclusiveMerge ∧ ExclusiveDecision) ∨ (ExclusiveMerge ∧ ExclusiveMerge)) → F(¬Final))")
    
    def analyze(self, petri_net: PetriNet) -> List[ValidationError]:
        """
        Analyze for conditional livelocks (UPDATED v4 - DETAILED DESCRIPTIONS)
        
        Detection strategy:
        1. Find all silent transitions (gateways)
        2. For each pair of silent transitions:
           - Check if they are connected (directly via place only)
           - NO labeled transition between them
        3. Classify gateway types (FIXED: proper XOR detection)
        4. Check if combination is problematic (12 patterns)
        5. Generate ValidationError with detailed description
        
        Args:
            petri_net: PetriNet to analyze
        
        Returns:
            List of ValidationError if livelock found
        """
        errors = []
        
        logger.info(f"Running {self.rule_name} analysis (v4)")
        
        # Find all silent transitions (potential gateways)
        silent_transitions = [t for t in petri_net.transitions if t.is_silent]
        
        logger.info(f"Found {len(silent_transitions)} silent transitions (gateways)")
        
        # Check each pair of silent transitions
        checked_pairs = set()
        
        for i, trans1 in enumerate(silent_transitions):
            for trans2 in silent_transitions[i+1:]:
                # Skip if already checked (avoid duplicates)
                pair_id = tuple(sorted([trans1.id, trans2.id]))
                if pair_id in checked_pairs:
                    continue
                checked_pairs.add(pair_id)
                
                # Check if directly connected (no labeled transition between)
                connection_info = self._check_direct_connection(trans1, trans2, petri_net)
                
                if connection_info['connected']:
                    # Classify gateway types (FIXED logic)
                    type1 = self._classify_gateway(trans1, petri_net)
                    type2 = self._classify_gateway(trans2, petri_net)
                    
                    logger.debug(f"Direct connection found: {type1} ({trans1.id[:20]}) {connection_info['direction']} {type2} ({trans2.id[:20]})")
                    
                    # Check if this is problematic combination
                    if self._is_problematic_combination(type1, type2, connection_info['direction']):
                        logger.warning(f"Livelock pattern detected: {type1} {connection_info['direction']} {type2}")
                        
                        error = self._generate_error(trans1, trans2, type1, type2, connection_info, petri_net)
                        errors.append(error)
        
        logger.info(f"{self.rule_name} found {len(errors)} error(s)")
        return errors
    
    def _check_direct_connection(self, trans1: Transition, trans2: Transition, petri_net: PetriNet) -> Dict:
        """
        Check if two transitions are directly connected (only place between, no labeled transition)
        
        FIXED: Use place IDs instead of Place objects for comparison
        
        Args:
            trans1: First transition
            trans2: Second transition
            petri_net: PetriNet object
        
        Returns:
            Dict with:
              - 'connected': bool
              - 'direction': str ("forward", "backward", "bidirectional", or "")
              - 'shared_places': list of place IDs
        """
        # Get place IDs (NOT objects!) - CRITICAL FIX
        trans1_output_ids = {p.id for p in petri_net.get_output_places(trans1.id)}
        trans2_input_ids = {p.id for p in petri_net.get_input_places(trans2.id)}
        trans2_output_ids = {p.id for p in petri_net.get_output_places(trans2.id)}
        trans1_input_ids = {p.id for p in petri_net.get_input_places(trans1.id)}
        
        # Check forward: trans1 → place → trans2
        forward_shared = trans1_output_ids & trans2_input_ids
        
        # Check backward: trans2 → place → trans1
        backward_shared = trans2_output_ids & trans1_input_ids
        
        if forward_shared and backward_shared:
            return {
                'connected': True,
                'direction': 'bidirectional',
                'shared_places': list(forward_shared | backward_shared)
            }
        elif forward_shared:
            return {
                'connected': True,
                'direction': 'forward',
                'shared_places': list(forward_shared)
            }
        elif backward_shared:
            return {
                'connected': True,
                'direction': 'backward',
                'shared_places': list(backward_shared)
            }
        else:
            return {
                'connected': False,
                'direction': '',
                'shared_places': []
            }
    
    def _classify_gateway(self, transition: Transition, petri_net: PetriNet) -> str:
        """
        Classify gateway type based on input/output structure (FIXED v3)
        
        CRITICAL FIX: Proper XOR Decision/Merge detection using sibling transitions
        
        Gateway types (based on 9 Petri Net transformation rules):
        
        Rule 6 - Parallel Fork (AND Split):
          - 1 silent transition, 1 input place, 2+ output places
          
        Rule 7 - Parallel Join (AND Join):
          - 1 silent transition, 2+ input places, 1 output place
          
        Rule 8 - Exclusive Decision (XOR Split):
          - MULTIPLE silent transitions (t_..._to_... pattern)
          - Each: 1 input, 1 output
          - Share SAME input place (siblings)
          
        Rule 9 - Exclusive Merge (XOR Join):
          - MULTIPLE silent transitions (t_..._to_... pattern)
          - Each: 1 input, 1 output
          - Output to SAME place (siblings)
        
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
        
        # Check if this is XOR choice/merge transition (Rule 8 & 9)
        is_xor_choice = "_to_" in trans_id_lower
        
        # Check for parallel keywords
        is_parallel = any(keyword in trans_id_lower for keyword in ["parallel", "and_", "_and", "fork", "join"])
        
        # === XOR DECISION/MERGE DETECTION (FIXED LOGIC) ===
        if is_xor_choice and num_inputs == 1 and num_outputs == 1:
            # Get sibling transitions from same input place
            input_place = inputs[0]
            siblings_from_same_input = petri_net.get_output_transitions(input_place.id)
            
            # Get sibling transitions to same output place
            output_place = outputs[0]
            siblings_to_same_output = petri_net.get_input_transitions(output_place.id)
            
            if len(siblings_from_same_input) >= 2:
                # Multiple transitions from SAME place → Exclusive Decision (XOR Split)
                return "ExclusiveDecision"
            
            elif len(siblings_to_same_output) >= 2:
                # Multiple transitions to SAME place → Exclusive Merge (XOR Join)
                return "ExclusiveMerge"
            
            else:
                # Single transition (1 input, 1 output) - likely IntermediateEvent
                return "IntermediateEvent"
        
        # === PARALLEL FORK (Rule 6) ===
        elif num_inputs == 1 and num_outputs >= 2:
            if is_parallel:
                return "ParallelFork"
            else:
                # Could be complex XOR fork (rare)
                return "ExclusiveDecision"
        
        # === PARALLEL JOIN (Rule 7) ===
        elif num_inputs >= 2 and num_outputs == 1:
            if is_parallel:
                return "ParallelJoin"
            else:
                # Could be complex XOR merge (rare)
                return "ExclusiveMerge"
        
        # === INTERMEDIATE EVENT ===
        elif num_inputs == 1 and num_outputs == 1:
            if not is_xor_choice:
                return "IntermediateEvent"
            else:
                # Fallback for XOR with 1-1 mapping
                return "ExclusiveDecision"
        
        else:
            return "Unknown"
    
    def _is_problematic_combination(self, type1: str, type2: str, direction: str) -> bool:
        """
        Check if gateway combination is problematic (one of 12 patterns)
        
        Problematic combinations (12 patterns):
        1.  ParallelFork → ParallelFork
        2.  ParallelFork → ExclusiveDecision
        3.  ParallelJoin → ParallelFork
        4.  ParallelJoin → ParallelJoin
        5.  ParallelJoin → ExclusiveDecision
        6.  ParallelJoin → ExclusiveMerge
        7.  ExclusiveDecision → ParallelFork
        8.  ExclusiveDecision → ExclusiveDecision
        9.  ExclusiveMerge → ParallelFork
        10. ExclusiveMerge → ParallelJoin
        11. ExclusiveMerge → ExclusiveDecision
        12. ExclusiveMerge → ExclusiveMerge
        
        Args:
            type1: First gateway type
            type2: Second gateway type
            direction: Connection direction
        
        Returns:
            True if problematic combination
        """
        # Skip intermediate events
        if type1 == "IntermediateEvent" or type2 == "IntermediateEvent":
            return False
        
        # Skip unknown types
        if type1 == "Unknown" or type2 == "Unknown":
            return False
        
        # 12 problematic pairs
        problematic_pairs = [
            ("ParallelFork", "ParallelFork"),           # 1
            ("ParallelFork", "ExclusiveDecision"),      # 2
            ("ParallelJoin", "ParallelFork"),           # 3
            ("ParallelJoin", "ParallelJoin"),           # 4
            ("ParallelJoin", "ExclusiveDecision"),      # 5
            ("ParallelJoin", "ExclusiveMerge"),         # 6
            ("ExclusiveDecision", "ParallelFork"),      # 7
            ("ExclusiveDecision", "ExclusiveDecision"), # 8
            ("ExclusiveMerge", "ParallelFork"),         # 9
            ("ExclusiveMerge", "ParallelJoin"),         # 10
            ("ExclusiveMerge", "ExclusiveDecision"),    # 11
            ("ExclusiveMerge", "ExclusiveMerge"),       # 12
        ]
        
        # Check forward direction
        if direction in ["forward", "bidirectional"]:
            if (type1, type2) in problematic_pairs:
                return True
        
        # Check backward direction
        if direction in ["backward", "bidirectional"]:
            if (type2, type1) in problematic_pairs:
                return True
        
        return False
    
    def _generate_error(self, trans1: Transition, trans2: Transition, 
                       type1: str, type2: str, connection_info: Dict, 
                       petri_net: PetriNet) -> ValidationError:
        """
        Generate ValidationError for conditional livelock (UPDATED v4)
        
        Updates in v4:
        - Detailed description with pattern-specific explanation
        - Added pattern_explanation to metadata
        - Consistent with Rule 1-3 description format
        
        Args:
            trans1: First transition
            trans2: Second transition
            type1: First gateway type
            type2: Second gateway type
            connection_info: Connection details
            petri_net: PetriNet object
        
        Returns:
            ValidationError object
        """
        # Determine order based on direction
        if connection_info['direction'] == 'backward':
            # Swap to maintain correct order
            trans1, trans2 = trans2, trans1
            type1, type2 = type2, type1
        
        element_type = "gateway"
        element_name = f"{type1} + {type2}"
        element_id = trans1.id
        
        # Generate DETAILED description (UPDATED v4)
        description = (f"Conditional Livelock terdeteksi: Gateway {type1} langsung terhubung ke gateway {type2} "
                      f"tanpa ada aktivitas (task/event) di antaranya. "
                      f"Gateway pertama: {type1} (id: {trans1.id[:20]}...), "
                      f"Gateway kedua: {type2} (id: {trans2.id[:20]}...). "
                      f"Pola koneksi ini dapat menyebabkan sistem berputar tanpa progress, "
                      f"karena {self._get_pattern_explanation(type1, type2)}. "
                      f"Ini adalah pola problematik #{self._get_pattern_number(type1, type2)} dari 12 kombinasi yang terdeteksi.")
        
        # Collect affected elements
        trans1_inputs = petri_net.get_input_places(trans1.id)
        trans1_outputs = petri_net.get_output_places(trans1.id)
        trans2_inputs = petri_net.get_input_places(trans2.id)
        trans2_outputs = petri_net.get_output_places(trans2.id)
        
        affected_elements = [trans1.id, trans2.id]
        affected_elements.extend([p.id for p in trans1_inputs])
        affected_elements.extend([p.id for p in trans1_outputs])
        affected_elements.extend([p.id for p in trans2_inputs])
        affected_elements.extend([p.id for p in trans2_outputs])
        
        # Add shared places
        affected_elements.extend(connection_info.get('shared_places', []))
        
        # Create ValidationError
        error = ValidationError(
            error_type=ErrorType.CONDITIONAL_LIVELOCK,
            description=description,
            element_type=element_type,
            element_name=element_name,
            element_id=element_id,
            diagram_id=f"Livelock_{trans1.id[:8]}",
            affected_elements=list(set(affected_elements)),  # Remove duplicates
            rule_formula=self.formula,
            severity=ErrorSeverity.WARNING,  # Livelock is Warning, not Critical
            metadata={
                "gateway1_type": type1,
                "gateway2_type": type2,
                "gateway1_id": trans1.id,
                "gateway2_id": trans2.id,
                "pattern_number": self._get_pattern_number(type1, type2),
                "pattern_explanation": self._get_pattern_explanation(type1, type2),  # NEW in v4
                "connection_direction": connection_info['direction'],
                "shared_places": connection_info.get('shared_places', [])
            }
        )
        
        return error
    
    def _get_pattern_explanation(self, type1: str, type2: str) -> str:
        """
        Get human-readable explanation for specific pattern (NEW in v4)
        
        Provides detailed explanation of why this gateway combination is problematic
        
        Args:
            type1: First gateway type
            type2: Second gateway type
        
        Returns:
            Human-readable explanation string in Indonesian
        """
        explanations = {
            ("ParallelFork", "ParallelFork"): "AND fork langsung ke AND fork tanpa sinkronisasi",
            ("ParallelFork", "ExclusiveDecision"): "AND fork langsung memicu XOR decision tanpa task",
            ("ParallelJoin", "ParallelFork"): "AND join langsung memicu AND fork baru tanpa aktivitas",
            ("ParallelJoin", "ParallelJoin"): "AND join langsung ke AND join tanpa proses",
            ("ParallelJoin", "ExclusiveDecision"): "AND join langsung memicu XOR decision",
            ("ParallelJoin", "ExclusiveMerge"): "AND join langsung ke XOR merge (mismatch struktur)",
            ("ExclusiveDecision", "ParallelFork"): "XOR decision langsung memicu AND fork",
            ("ExclusiveDecision", "ExclusiveDecision"): "XOR decision langsung ke XOR decision tanpa aktivitas",
            ("ExclusiveMerge", "ParallelFork"): "XOR merge langsung memicu AND fork",
            ("ExclusiveMerge", "ParallelJoin"): "XOR merge langsung ke AND join (mismatch struktur)",
            ("ExclusiveMerge", "ExclusiveDecision"): "XOR merge langsung memicu XOR decision baru",
            ("ExclusiveMerge", "ExclusiveMerge"): "XOR merge langsung ke XOR merge tanpa task",
        }
        
        return explanations.get((type1, type2), "kombinasi gateway yang tidak optimal")
    
    def _get_pattern_number(self, type1: str, type2: str) -> int:
        """
        Get pattern number (1-12) for metadata
        
        Maps gateway combination to its pattern number in the 12 problematic patterns
        
        Args:
            type1: First gateway type
            type2: Second gateway type
        
        Returns:
            Pattern number (1-12), or 0 if not found
        """
        patterns = [
            ("ParallelFork", "ParallelFork"),           # 1
            ("ParallelFork", "ExclusiveDecision"),      # 2
            ("ParallelJoin", "ParallelFork"),           # 3
            ("ParallelJoin", "ParallelJoin"),           # 4
            ("ParallelJoin", "ExclusiveDecision"),      # 5
            ("ParallelJoin", "ExclusiveMerge"),         # 6
            ("ExclusiveDecision", "ParallelFork"),      # 7
            ("ExclusiveDecision", "ExclusiveDecision"), # 8
            ("ExclusiveMerge", "ParallelFork"),         # 9
            ("ExclusiveMerge", "ParallelJoin"),         # 10
            ("ExclusiveMerge", "ExclusiveDecision"),    # 11
            ("ExclusiveMerge", "ExclusiveMerge"),       # 12
        ]
        
        try:
            return patterns.index((type1, type2)) + 1
        except ValueError:
            return 0  # Not found