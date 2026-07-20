"""
Rule 3: Improper Structuring Deadlock Detection (UPDATED v4)

Formula: G(((ExclusiveDecision ∧ path1 ∧ ¬path2) ∧ ◊(ParallelJoin_waiting)) → ◊(deadlock))

Detects: Gateway type mismatch where opening and closing gateways don't match

Concept:
Improper Structuring occurs when:
- XOR Split (choose one path) closes with AND Join (wait for all paths) → MISMATCH
- AND Fork (split all paths) closes with XOR Merge (expect one path) → MISMATCH

Valid patterns (NOT improper):
- XOR Split → XOR Merge (match)
- AND Fork → AND Join (match)
- XOR Split → [nested structures] → XOR Merge (nested is OK)

Detection Strategy (FIXED in v4):
1. Find all XOR Splits (PLACES with multiple output silent transitions - sibling group)
2. Find all AND Forks (TRANSITIONS with 1 input, 2+ outputs, parallel keywords)
3. For each opening gateway, find its closing gateway (convergence point)
4. Check if opening and closing types match
5. Report mismatch as Improper Structuring

Updates in v4: 🔥 CRITICAL FIX
- Fixed XOR Split detection: Now detects by PLACE with multiple output silent transitions
  (not single transition with multiple outputs - that was wrong!)
- Based on Petri Net Transformation Rule 8 (Exclusive Decision):
  P(x,D) → t_choice_n[τ] → P_chosen_n
- XOR Split = multiple sibling transitions from same source place
- AND Join detection improved to recognize transitions without parallel keywords
- _find_closing_gateway() now handles both Place (XOR) and Transition (AND) inputs
- Updated _classify_gateway() for better XOR Merge and AND Join recognition
- Now correctly detects XOR Split → AND Join mismatch (Example_ImproperDeadlock2.pnml)

Author: Fixed based on 9 Petri Net Transformation Rules
Date: 2025-11-30
Version: 4
"""

from typing import List, Dict, Optional, Union
from collections import defaultdict, deque
import logging

from bpmn_ltl.core.models import PetriNet, ValidationError, ErrorType, ErrorSeverity, Transition, Place
from .base_rule import BaseRule

logger = logging.getLogger(__name__)


class ImproperStructuringDeadlockRule(BaseRule):
    """
    Improper Structuring Deadlock Rule (UPDATED v4 - CRITICAL FIX)
    
    Detects gateway type mismatch:
    - XOR Split → AND Join (wrong!)
    - AND Fork → XOR Merge (wrong!)
    
    Allows:
    - XOR Split → XOR Merge (correct)
    - AND Fork → AND Join (correct)
    - Nested structures (as long as outer matches)
    
    KEY FIX in v4:
    XOR Split = PLACE with multiple output silent transitions (sibling group)
    NOT a single transition with multiple outputs! 
    
    Based on Petri Net Transformation Rules:
    - Rule 8 (XOR): P(x,D) → t_choice_n[τ] → P_chosen_n
    - Rule 7 (AND): [P(x1,J), P(x2,J), ...] → t(J)[τ] → P(J,y)
    
    Formula: G(((ExclusiveDecision ∧ path1 ∧ ¬path2) ∧ ◊(ParallelJoin_waiting)) → ◊(deadlock))
    """
    
    def get_rule_name(self) -> str:
        # Emits Resource Deadlock (gateway type mismatch at convergence). The
        # class keeps its historical name to avoid import churn; PNML has no
        # BPMN-syntactic "improper structuring" because that info is lost in
        # the BPMN→PetriNet conversion.
        return "Resource Deadlock (Gateway Mismatch)"
    
    def get_formula(self) -> str:
        return "G(((ExclusiveDecision ∧ path1 ∧ ¬path2) ∧ ◊(ParallelJoin_waiting)) → ◊(deadlock))"
    
    def analyze(self, petri_net: PetriNet) -> List[ValidationError]:
        """
        Analyze for improper structuring deadlocks (UPDATED v4)
        
        Detection strategy:
        1. Find all XOR Splits (PLACES with multiple output silent transitions)
        2.  For each XOR Split place, find closing gateway
        3. If closing is AND Join → IMPROPER (mismatch)
        4. Find all AND Forks (TRANSITIONS with 1 input, 2+ outputs, parallel)
        5. For each AND Fork, find closing gateway
        6.  If closing is XOR Merge → IMPROPER (mismatch)
        
        Args:
            petri_net: PetriNet to analyze
        
        Returns:
            List of ValidationError if improper structuring found
        """
        errors = []
        
        logger.info(f"Running {self.rule_name} analysis (v4)")
        
        # Check XOR Splits → closing gateway
        # CRITICAL: XOR Splits are PLACES (not transitions!)
        xor_split_places = self._find_xor_splits(petri_net)
        logger.info(f"Found {len(xor_split_places)} XOR Split place(s)")
        
        for xor_split_place in xor_split_places:
            logger.debug(f"Analyzing XOR Split at place: {xor_split_place.id[:30]}")
            closing_gateway = self._find_closing_gateway(xor_split_place, petri_net)
            
            if closing_gateway:
                closing_type = self._classify_gateway(closing_gateway, petri_net)
                logger.debug(f"  Closing gateway: {closing_gateway.id[:30]} (type: {closing_type})")
                
                # XOR Split must close with XOR Merge; AND/OR join = mismatch
                if closing_type in ("ParallelJoin", "InclusiveMerge"):
                    logger.warning(f"Gateway mismatch: XOR (place {xor_split_place.id[:30]}) -> {closing_type} {closing_gateway.id[:30]}")
                    errors.append(self._generate_error(
                        xor_split_place, closing_gateway,
                        "ExclusiveDecision", closing_type, petri_net))
                else:
                    logger.debug(f"  → Match OK: XOR Split → {closing_type}")
            else:
                logger.debug(f"  → No closing gateway found (might be OK for open-ended flows)")
        
        # Check AND Forks → closing gateway
        and_forks = self._find_and_forks(petri_net)
        logger.info(f"Found {len(and_forks)} AND Fork(s)")
        
        for and_fork in and_forks:
            logger.debug(f"Analyzing AND Fork: {and_fork.id[:30]}")
            closing_gateway = self._find_closing_gateway(and_fork, petri_net)
            
            if closing_gateway:
                closing_type = self._classify_gateway(closing_gateway, petri_net)
                logger.debug(f"  Closing gateway: {closing_gateway.id[:30]} (type: {closing_type})")
                
                # AND Fork must close with AND Join; XOR/OR join = mismatch
                if closing_type in ("ExclusiveMerge", "InclusiveMerge"):
                    logger.warning(f"Gateway mismatch: AND {and_fork.id[:30]} -> {closing_type} {closing_gateway.id[:30]}")
                    errors.append(self._generate_error(
                        and_fork, closing_gateway,
                        "ParallelFork", closing_type, petri_net))
                else:
                    logger.debug(f"  → Match OK: AND Fork → {closing_type}")

        # Check OR (Inclusive) Forks → closing gateway (advisor revision 2026-06-19)
        or_forks = self._find_or_forks(petri_net)
        logger.info(f"Found {len(or_forks)} OR Fork(s)")
        for or_fork in or_forks:
            closing_gateway = self._find_closing_gateway(or_fork, petri_net)
            if closing_gateway:
                closing_type = self._classify_gateway(closing_gateway, petri_net)
                # OR Fork must close with OR Join; XOR/AND join = mismatch
                if closing_type in ("ExclusiveMerge", "ParallelJoin"):
                    logger.warning(f"Gateway mismatch: OR {or_fork.id[:30]} -> {closing_type} {closing_gateway.id[:30]}")
                    errors.append(self._generate_error(
                        or_fork, closing_gateway,
                        "InclusiveDecision", closing_type, petri_net))
                else:
                    logger.debug(f"  → Match OK: OR Fork → {closing_type}")
            else:
                logger.debug(f"  → No closing gateway found")
        
        logger.info(f"{self.rule_name} found {len(errors)} error(s)")
        return errors
    
    def _find_xor_splits(self, petri_net: PetriNet) -> List[Place]:
        """
        Find XOR Split PLACES (CRITICAL FIX in v4!)
        
        Pattern (based on Rule 8 - Exclusive Decision):
        P(x,D) → t_choice_n[τ] → P_chosen_n
        
        XOR Split = PLACE with 2+ output SILENT transitions (sibling group)
        NOT a single transition with multiple outputs!
        
        Args:
            petri_net: PetriNet object
        
        Returns:
            List of PLACES representing XOR Splits
        """
        xor_split_places = []
        
        for place in petri_net.places:
            output_transitions = petri_net.get_output_transitions(place.id)
            
            # Filter silent transitions only
            silent_outputs = [t for t in output_transitions if t.is_silent]
            
            if len(silent_outputs) >= 2:
                # Check if they are XOR choices (not parallel keywords)
                is_xor_group = all(
                    not any(kw in t.id.lower() for kw in ["parallel", "and_", "_and", "fork"])
                    for t in silent_outputs
                )
                
                if is_xor_group:
                    xor_split_places.append(place)
                    logger.debug(f"  XOR Split found at place: {place.id[:30]} ({len(silent_outputs)} choice transitions)")
        
        return xor_split_places
    
    def _find_and_forks(self, petri_net: PetriNet) -> List[Transition]:
        """
        Find AND Fork transitions (ParallelFork)
        
        Pattern (based on Rule 6 - Parallel Fork):
        P(x,F) → t(F)[τ] → [P(F,y1), P(F,y2), ...]
        
        AND Fork = 1 input, 2+ outputs, silent transition with "parallel"/"and" keywords
        
        Args:
            petri_net: PetriNet object
        
        Returns:
            List of AND Fork transitions
        """
        and_forks = []
        
        for transition in petri_net.transitions:
            if not transition.is_silent:
                continue
            
            inputs = petri_net.get_input_places(transition.id)
            outputs = petri_net.get_output_places(transition.id)
            
            # AND Fork: 1 input, 2+ outputs
            if len(inputs) == 1 and len(outputs) >= 2:
                # Check for parallel keywords
                trans_id_lower = transition.id.lower()
                is_parallel = any(kw in trans_id_lower for kw in ["parallel", "and_", "_and", "fork"])
                
                if is_parallel:
                    and_forks.append(transition)
                    logger.debug(f"  AND Fork found: {transition.id[:30]} ({len(outputs)} outputs)")

        return and_forks

    def _find_or_forks(self, petri_net: PetriNet) -> List[Transition]:
        """
        Find OR (Inclusive) Fork transitions.

        Inclusive gateways are converted to a SINGLE silent transition
        (id mengandung "inclusivegateway"), 1 input → 2+ outputs — mirip AND fork
        tetapi dengan kata kunci inklusif. Ditambahkan untuk mendeteksi mismatch
        lintas-tipe yang melibatkan OR (revisi dosen 2026-06-19).
        """
        or_forks = []
        for transition in petri_net.transitions:
            if not transition.is_silent:
                continue
            inputs = petri_net.get_input_places(transition.id)
            outputs = petri_net.get_output_places(transition.id)
            if len(inputs) == 1 and len(outputs) >= 2:
                if "inclusive" in transition.id.lower():
                    or_forks.append(transition)
                    logger.debug(f"  OR Fork found: {transition.id[:30]} ({len(outputs)} outputs)")
        return or_forks
    
    def _find_closing_gateway(self, opening_element: Union[Place, Transition], 
                             petri_net: PetriNet) -> Optional[Transition]:
        """
        Find the closing gateway for an opening element (UPDATED v4)
        
        Strategy:
        1. Determine starting places based on element type:
           - If Place (XOR Split): Get all output transitions' output places
           - If Transition (AND Fork): Get output places directly
        2. Follow each path and collect gateways encountered
        3. Find gateway that is reached by MULTIPLE paths (convergence point)
        4. That gateway is the closing gateway
        
        Updates in v4:
        - Now handles both Place (XOR Split) and Transition (AND Fork) as input
        - XOR Split (Place) → get output transitions → their output places
        - AND Fork (Transition) → get output places directly
        
        Args:
            opening_element: Place (XOR Split) or Transition (AND Fork)
            petri_net: PetriNet object
        
        Returns:
            Closing gateway transition (or None if not found)
        """
        # Determine starting points based on element type
        if isinstance(opening_element, Place):
            # XOR Split = place with multiple output transitions
            logger.debug(f"  Finding closing for XOR Split (place): {opening_element.id[:25]}")
            output_transitions = petri_net.get_output_transitions(opening_element.id)
            
            # Get output places from all choice transitions
            start_places = []
            for trans in output_transitions:
                if trans.is_silent:  # Only follow silent transitions (XOR choices)
                    start_places.extend(petri_net.get_output_places(trans.id))
            
            logger.debug(f"    XOR Split has {len(output_transitions)} choice transitions → {len(start_places)} paths")
        
        elif isinstance(opening_element, Transition):
            # AND Fork = transition with multiple outputs
            logger.debug(f"  Finding closing for AND Fork (transition): {opening_element.id[:25]}")
            start_places = petri_net.get_output_places(opening_element.id)
            logger.debug(f"    AND Fork has {len(start_places)} output paths")
        
        else:
            logger.warning(f"  Unknown opening element type: {type(opening_element)}")
            return None
        
        if len(start_places) < 2:
            logger.debug(f"    → Not enough paths (< 2)")
            return None
        
        # Track which gateways each path reaches
        gateway_reach_count = defaultdict(int)
        gateway_details = {}
        
        for i, start_place in enumerate(start_places):
            logger.debug(f"    Path {i+1} from {start_place.id[:20]}")
            reachable_gateways = self._get_reachable_gateways(start_place, petri_net, max_depth=35)
            logger.debug(f"      → {len(reachable_gateways)} gateway(s) reached")

            # FIX (nesting): count each gateway at most ONCE per branch so a join is
            # a true convergence only when reached by >= 2 DISTINCT branches — not by
            # multiple sub-paths inside a single (nested) branch.
            seen_in_branch = {}
            for gateway in reachable_gateways:
                if gateway.id not in seen_in_branch:
                    seen_in_branch[gateway.id] = gateway
            for gid, gateway in seen_in_branch.items():
                gateway_reach_count[gid] += 1
                gateway_details[gid] = gateway
                logger.debug(f"        • {gid[:25]} (branches: {gateway_reach_count[gid]})")
        
        # Find convergence point (gateway reached by at least 2 paths)
        candidates = []
        
        for gateway_id, reach_count in gateway_reach_count.items():
            if reach_count >= 2:  # Multiple paths converge here
                gateway = gateway_details.get(gateway_id)
                
                if not gateway:
                    continue
                
                # Verify this is a join/merge: either a multi-input transition
                # (AND/OR join) OR a per-branch XOR merge rep (1-in, but its output
                # place is fed by >=2 silent transitions).
                inputs = petri_net.get_input_places(gateway_id)
                is_join = len(inputs) >= 2
                is_xor_merge_rep = False
                if not is_join:
                    outs = petri_net.get_output_places(gateway_id)
                    if outs:
                        sib = [t for t in petri_net.get_input_transitions(outs[0].id) if t.is_silent]
                        is_xor_merge_rep = len(sib) >= 2
                if is_join or is_xor_merge_rep:
                    rank = len(inputs) if is_join else 2
                    candidates.append((gateway, reach_count, rank))
                    logger.debug(f"    Convergence candidate: {gateway_id[:25]} (paths: {reach_count}, rank: {rank})")
        
        # Select best candidate (prioritize gateway reached by most paths)
        if candidates:
            # Sort by reach_count (descending), then by input count (descending)
            candidates.sort(key=lambda x: (x[1], x[2]), reverse=True)
            best_gateway = candidates[0][0]
            logger.debug(f"    → Closing gateway selected: {best_gateway.id[:25]}")
            return best_gateway
        
        logger.debug(f"    → No closing gateway found")
        return None
    
    def _get_reachable_gateways(self, start_place: Place, petri_net: PetriNet, 
                               max_depth: int = 35) -> List[Transition]:
        """
        Get all gateways reachable from start_place
        
        Uses BFS to traverse graph and collect gateway transitions
        
        Args:
            start_place: Starting place
            petri_net: PetriNet object
            max_depth: Maximum search depth (default: 35)
        
        Returns:
            List of reachable gateway transitions
        """
        visited = set()
        queue = deque([(start_place.id, 0)])
        reachable_gateways = []
        
        while queue:
            current_id, depth = queue.popleft()
            
            if depth > max_depth:
                continue
            
            if current_id in visited:
                continue
            
            visited.add(current_id)

            # XOR-merge convergence: a PLACE fed by >=2 silent transitions is the
            # merge point of a per-branch XOR/EventBased merge (merge transitions are
            # 1-in/1-out, so the convergence is the place, not a transition). Represent
            # it by a CANONICAL input merge transition (smallest id) so all branches
            # reaching this place agree on the same closing id.
            if current_id != start_place.id:
                in_silent = [t for t in petri_net.get_input_transitions(current_id) if t.is_silent]
                if len(in_silent) >= 2:
                    reachable_gateways.append(min(in_silent, key=lambda t: t.id))

            # Get transitions from this place
            next_transitions = petri_net.get_output_transitions(current_id)

            for trans in next_transitions:
                # Check if this is a gateway (silent with multiple inputs/outputs)
                if trans.is_silent:
                    inputs = petri_net.get_input_places(trans.id)
                    outputs = petri_net.get_output_places(trans.id)

                    # Gateway = multiple inputs OR multiple outputs
                    if len(inputs) >= 2 or len(outputs) >= 2:
                        reachable_gateways.append(trans)
                
                # Continue traversal to next places
                next_places = petri_net.get_output_places(trans.id)
                for next_place in next_places:
                    if next_place.id not in visited:
                        queue.append((next_place.id, depth + 1))
        
        return reachable_gateways
    
    def _classify_gateway(self, transition: Transition, petri_net: PetriNet) -> str:
        """
        Classify gateway type (UPDATED v4 for better detection)
        
        Returns:
        - "ExclusiveDecision" (XOR Split)
        - "ExclusiveMerge" (XOR Join)
        - "ParallelFork" (AND Fork)
        - "ParallelJoin" (AND Join)
        - "IntermediateEvent"
        - "Unknown"
        
        Updates in v4:
        - Better AND Join detection (recognizes transitions without parallel keywords)
        - Improved XOR Merge detection
        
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

        # XOR choice/merge transitions: converter encodes per-branch with
        # "_split_"/"_merge_" tokens (legacy "_to_" also kept).
        is_xor_choice = any(k in trans_id_lower for k in ("_to_", "_split_", "_merge_"))

        # Check for parallel keywords
        is_parallel = any(keyword in trans_id_lower for keyword in ["parallel", "and_", "_and", "fork", "join"])
        # Check for inclusive (OR) keyword
        is_inclusive = "inclusive" in trans_id_lower

        # === XOR DECISION/MERGE DETECTION ===
        if is_xor_choice and num_inputs == 1 and num_outputs == 1:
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
        
        # === FORK (1 input, 2+ outputs): OR / AND / XOR ===
        elif num_inputs == 1 and num_outputs >= 2:
            if is_inclusive:
                return "InclusiveDecision"
            if is_parallel:
                return "ParallelFork"
            else:
                # Could be XOR Split (but we detect those by place, not transition)
                return "ExclusiveDecision"
        
        # === PARALLEL JOIN (CRITICAL FIX in v4) ===
        elif num_inputs >= 2 and num_outputs == 1:
            # Check if this is XOR Merge (siblings pattern)
            if is_xor_choice:
                # XOR Merge = multiple transitions converging to same output
                output_place = outputs[0]
                siblings_to_same_output = petri_net.get_input_transitions(output_place.id)
                
                # If this transition has siblings going to same output, it's XOR Merge
                if len(siblings_to_same_output) >= 2:
                    # Verify siblings are XOR (not parallel)
                    is_xor_siblings = all(
                        not any(kw in t.id.lower() for kw in ["parallel", "and_"])
                        for t in siblings_to_same_output
                    )
                    if is_xor_siblings:
                        return "ExclusiveMerge"
            
            # Inclusive (OR) Join: multiple inputs → 1 output with inclusive keyword
            if is_inclusive:
                return "InclusiveMerge"

            # Otherwise, it's AND Join (default for multiple inputs → 1 output)
            # AND Join can have parallel keywords OR no keywords
            return "ParallelJoin"
        
        # === INTERMEDIATE EVENT ===
        elif num_inputs == 1 and num_outputs == 1:
            if not is_xor_choice:
                return "IntermediateEvent"
            else:
                return "ExclusiveDecision"
        
        else:
            return "Unknown"
    
    def _generate_error(self, opening_element: Union[Place, Transition], 
                       closing_gateway: Transition,
                       opening_type: str, closing_type: str, 
                       petri_net: PetriNet) -> ValidationError:
        """
        Generate ValidationError for improper structuring (UPDATED v4)
        
        Updates in v4:
        - Handles both Place (XOR Split) and Transition (AND Fork) as opening element
        - Better description generation
        
        Args:
            opening_element: Place (XOR Split) or Transition (AND Fork)
            closing_gateway: Closing gateway (mismatched type)
            opening_type: Opening gateway type name
            closing_type: Closing gateway type name
            petri_net: PetriNet object
        
        Returns:
            ValidationError object
        """
        # Get element ID based on type
        if isinstance(opening_element, Place):
            element_id = opening_element.id
            element_type = "gateway"
            
            # For XOR Split (place), get representative transition for metadata
            output_trans = petri_net.get_output_transitions(opening_element.id)
            representative_trans = output_trans[0].id if output_trans else element_id
        else:
            element_id = opening_element.id
            element_type = "gateway"
            representative_trans = element_id
        
        # Map gateway type -> kind (XOR/AND) so the label matches the BPMN side.
        _kind = {
            "ExclusiveDecision": "XOR", "ExclusiveMerge": "XOR",
            "ParallelFork": "AND", "ParallelJoin": "AND",
            "InclusiveDecision": "OR", "InclusiveMerge": "OR",
        }
        split_kind = _kind.get(opening_type, "XOR")
        join_kind = _kind.get(closing_type, "XOR")
        sub_type = f"{split_kind}-{join_kind} Mismatch"
        element_name = f"{opening_type} → {closing_type}"

        # Generate description
        description = (f"Resource Deadlock ({sub_type}): {opening_type} (id {element_id[:20]}...) menutup "
                      f"di {closing_type} (id {closing_gateway.id[:20]}...) yang bertipe berbeda. Split "
                      f"{split_kind} berpasangan dengan join {join_kind} di titik konvergensi → "
                      f"ketidakseimbangan aliran token dan potensi deadlock.")
        
        # Collect affected elements
        if isinstance(opening_element, Place):
            affected_elements = [element_id, closing_gateway.id]
            # Add choice transitions
            output_trans = petri_net.get_output_transitions(opening_element.id)
            for trans in output_trans:
                affected_elements.append(trans.id)
                affected_elements.extend([p.id for p in petri_net.get_output_places(trans.id)])
        else:
            opening_outputs = petri_net.get_output_places(opening_element.id)
            affected_elements = [element_id, closing_gateway.id]
            affected_elements.extend([p.id for p in opening_outputs])
        
        closing_inputs = petri_net.get_input_places(closing_gateway.id)
        affected_elements.extend([p.id for p in closing_inputs])
        
        # Create ValidationError (gateway type mismatch == Resource Deadlock, to
        # match the BPMN side; PNML cannot detect BPMN-syntactic improper structuring).
        error = ValidationError(
            error_type=ErrorType.RESOURCE_DEADLOCK,
            description=description,
            element_type=element_type,
            element_name=element_name,
            element_id=element_id,
            diagram_id=f"ResourceDeadlock_{split_kind}{join_kind}_{element_id[:8]}",
            affected_elements=list(set(affected_elements)),  # Remove duplicates
            rule_formula=self.formula,
            severity=ErrorSeverity.CRITICAL,
            metadata={
                "sub_type": sub_type,
                "opening_element_id": element_id,
                "opening_element_type": "Place" if isinstance(opening_element, Place) else "Transition",
                "opening_gateway_type": opening_type,
                "split_kind": split_kind,
                "closing_gateway_id": closing_gateway.id,
                "closing_gateway_type": closing_type,
                "join_kind": join_kind,
                "mismatch": f"{opening_type} → {closing_type}",
                "representative_transition": representative_trans,
                "representation": "pnml",
            }
        )
        
        return error