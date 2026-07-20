"""
Rule 1: Loop Deadlock Detection (PetriNet).

Aligned with the BPMN-side rule (``analyzers/bpmn/rules/rule_01``) so that both
representations test the SAME LTL property and the formal-checking comparison is
meaningful:

    A cycle is a loop deadlock iff it cannot reach a final (sink) state.
      - Infinite Loop : the cycle has no arc leaving it (no exit at all).
      - Missing Exit  : the cycle has exit arcs but none reaches a sink place.

Formula (corrected, see rule_Based.md / hasil_temuan.md):
    □(inLoop → ♢(¬loopCondition ∨ exitPath)) ∧ □(inLoop → ♢endEvent)

NOTE — change history: the previous implementation flagged any cycle that merely
*contained an XOR gateway* (``G((loop ∧ XOR) → F(deadlock))``). That heuristic had
no reachability check, so it over-reported healthy loops and never agreed with the
BPMN side (zero overlap). It has been replaced by sink-reachability detection.
The fragile keyword-based ``_classify_gateway`` is no longer needed here.
"""

from typing import List, Dict, Set, Optional
import logging

from bpmn_ltl.core.models import PetriNet, ValidationError, ErrorType, ErrorSeverity
from .base_rule import BaseRule

logger = logging.getLogger(__name__)


class LoopDeadlockRule(BaseRule):
    """Detect cycles in a Petri Net that cannot reach a sink (final) place."""

    def get_rule_name(self) -> str:
        return "Loop Deadlock"

    def get_formula(self) -> str:
        return "□(inLoop → ♢(¬loopCondition ∨ exitPath)) ∧ □(inLoop → ♢endEvent)"

    def analyze(self, petri_net: PetriNet) -> List[ValidationError]:
        errors: List[ValidationError] = []

        graph = self._build_graph(petri_net)
        sinks = self._find_sink_places(petri_net)

        for cycle in self._detect_cycles(graph):
            node_set = set(cycle[:-1]) if len(cycle) > 1 else set(cycle)

            has_exit_edge = False        # some arc leaves the cycle
            exit_reaches_sink = False    # an exit eventually reaches a sink place
            for nid in node_set:
                for succ in graph.get(nid, set()):
                    if succ not in node_set:
                        has_exit_edge = True
                        if self._can_reach_sink(graph, succ, sinks, blocked=node_set):
                            exit_reaches_sink = True
                            break
                if exit_reaches_sink:
                    break

            if exit_reaches_sink:
                continue  # healthy loop — a final state is reachable

            sub = "Missing Exit" if has_exit_edge else "Infinite Loop"
            errors.append(self._error(petri_net, cycle, node_set, sub, has_exit_edge))

        logger.info(f"PetriNet Loop Deadlock found {len(errors)} error(s)")
        return errors

    # ----- graph / reachability helpers ------------------------------------

    def _build_graph(self, petri_net: PetriNet) -> Dict[str, Set[str]]:
        """Directed adjacency (place/transition ids → successor ids) from arcs."""
        graph: Dict[str, Set[str]] = {}
        for place in petri_net.places:
            graph[place.id] = set()
        for transition in petri_net.transitions:
            graph[transition.id] = set()
        for arc in petri_net.arcs:
            graph.setdefault(arc.source, set()).add(arc.target)
            graph.setdefault(arc.target, set())
        return graph

    def _find_sink_places(self, petri_net: PetriNet) -> Set[str]:
        """
        Identify final/sink places. Priority:
          1. places carrying tokens in ``final_marking`` (if provided);
          2. otherwise, structural sinks = places with no outgoing arc.
        """
        if petri_net.final_marking is not None:
            marked = {pid for pid, n in petri_net.final_marking.tokens.items() if n > 0}
            if marked:
                return marked
        return {p.id for p in petri_net.places
                if not petri_net.get_outgoing_arcs(p.id)}

    def _can_reach_sink(self, graph: Dict[str, Set[str]], start: str,
                        sinks: Set[str], blocked: Optional[Set[str]] = None) -> bool:
        """BFS: can a sink place be reached from ``start`` avoiding ``blocked``?"""
        from collections import deque
        blocked = blocked or set()
        if start in sinks:
            return True
        q = deque([start])
        seen = {start}
        while q:
            cur = q.popleft()
            if cur in sinks:
                return True
            for nb in graph.get(cur, set()):
                if nb not in seen and nb not in blocked:
                    seen.add(nb)
                    q.append(nb)
        return False

    def _detect_cycles(self, graph: Dict[str, Set[str]]) -> List[List[str]]:
        """DFS cycle detection, de-duplicated by node set."""
        cycles: List[List[str]] = []
        visited: Set[str] = set()
        stack: List[str] = []
        on_stack: Set[str] = set()

        def dfs(node: str):
            visited.add(node)
            stack.append(node)
            on_stack.add(node)
            for nb in graph.get(node, set()):
                if nb not in visited:
                    dfs(nb)
                elif nb in on_stack:
                    idx = stack.index(nb)
                    cycle = stack[idx:] + [nb]
                    if len(cycle) > 2:  # at least place↔transition mutual loop
                        cycles.append(cycle)
            stack.pop()
            on_stack.discard(node)

        for node in list(graph.keys()):
            if node not in visited:
                dfs(node)

        unique: List[List[str]] = []
        seen = []
        for cycle in cycles:
            key = frozenset(cycle[:-1])
            if key and key not in seen:
                seen.append(key)
                unique.append(cycle)
        return unique

    # ----- error construction ----------------------------------------------

    def _error(self, petri_net: PetriNet, cycle: List[str], node_set: Set[str],
               sub: str, has_exit_edge: bool) -> ValidationError:
        primary = cycle[0]
        return ValidationError(
            error_type=ErrorType.LOOP_DEADLOCK,
            description=(
                f"Loop Deadlock ({sub}): ditemukan siklus berisi {len(node_set)} "
                f"elemen Petri Net yang tidak dapat mencapai sink/end place. "
                + ("Tidak ada jalur keluar dari siklus." if not has_exit_edge
                   else "Ada jalur keluar tetapi tidak menuju sink/end place.")
            ),
            element_type="loop",
            element_name=sub,
            element_id=primary,
            diagram_id=f"LoopDeadlock_{primary[:8]}",
            affected_elements=list(node_set),
            rule_formula=self.formula,
            severity=ErrorSeverity.CRITICAL,
            metadata={
                "sub_type": sub,
                "cycle_path": cycle,
                "cycle_length": len(node_set),
                "has_exit_edge": has_exit_edge,
                "representation": "pnml",
            },
        )
