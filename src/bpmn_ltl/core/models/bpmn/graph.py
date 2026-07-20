"""
BpmnGraph — in-memory graph view of one BPMN model parsed from JSON.

BPMN-side counterpart of ``PetriNet`` and the input to ``BpmnLTLEngine``.

Adjacency model:
- ``BpmnElement.incoming`` / ``.outgoing`` hold **flow ids** (not element ids).
- A sequence ``Flow`` connects ``source`` element → ``target`` element.
- So ``successors(e)`` = for each outgoing sequence flow of ``e``, its target element.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .elements import BpmnElement, Flow, Pool
from .enums import ElementType, FlowType, GatewayRole, GatewaySubType


@dataclass
class BpmnGraph:
    """Parsed BPMN model as a graph of elements connected by flows."""

    model_id: str
    name: Optional[str] = None
    elements: Dict[str, BpmnElement] = field(default_factory=dict)   # id -> element
    flows: Dict[str, Flow] = field(default_factory=dict)            # id -> flow
    pools: Dict[str, Pool] = field(default_factory=dict)           # id -> pool
    metadata: Dict[str, object] = field(default_factory=dict)

    # ----- trivial accessors ----------------------------------------------

    def get_element(self, element_id: str) -> Optional[BpmnElement]:
        return self.elements.get(element_id)

    def get_flow(self, flow_id: str) -> Optional[Flow]:
        return self.flows.get(flow_id)

    def gateways(self) -> List[BpmnElement]:
        return [e for e in self.elements.values() if e.is_gateway]

    def tasks(self) -> List[BpmnElement]:
        return [e for e in self.elements.values() if e.is_task]

    def events(self) -> List[BpmnElement]:
        return [e for e in self.elements.values()
                if e.type in (ElementType.START_EVENT, ElementType.END_EVENT,
                              ElementType.INTERMEDIATE_EVENT)]

    def start_events(self) -> List[BpmnElement]:
        return [e for e in self.elements.values() if e.type == ElementType.START_EVENT]

    def end_events(self) -> List[BpmnElement]:
        return [e for e in self.elements.values() if e.type == ElementType.END_EVENT]

    def sequence_flows(self) -> List[Flow]:
        return [f for f in self.flows.values() if f.flow_type == FlowType.SEQUENCE]

    def message_flows(self) -> List[Flow]:
        return [f for f in self.flows.values() if f.flow_type == FlowType.MESSAGE]

    # ----- traversal -------------------------------------------------------

    def successors(self, element_id: str) -> List[BpmnElement]:
        """Direct successor elements following outgoing sequence flows."""
        elem = self.elements.get(element_id)
        if elem is None:
            return []
        result: List[BpmnElement] = []
        for fid in elem.outgoing:
            flow = self.flows.get(fid)
            if flow is None or flow.flow_type != FlowType.SEQUENCE:
                continue
            tgt = self.elements.get(flow.target) if flow.target else None
            if tgt is not None:
                result.append(tgt)
        return result

    def predecessors(self, element_id: str) -> List[BpmnElement]:
        """Direct predecessor elements via incoming sequence flows."""
        elem = self.elements.get(element_id)
        if elem is None:
            return []
        result: List[BpmnElement] = []
        for fid in elem.incoming:
            flow = self.flows.get(fid)
            if flow is None or flow.flow_type != FlowType.SEQUENCE:
                continue
            src = self.elements.get(flow.source) if flow.source else None
            if src is not None:
                result.append(src)
        return result

    def in_degree(self, element_id: str) -> int:
        elem = self.elements.get(element_id)
        return len(elem.incoming) if elem else 0

    def out_degree(self, element_id: str) -> int:
        elem = self.elements.get(element_id)
        return len(elem.outgoing) if elem else 0

    # ----- gateway classification -----------------------------------------

    def gateway_kind(self, element_id: str) -> Optional[str]:
        """Return 'XOR' | 'AND' | 'OR' | None from the gateway subType."""
        elem = self.elements.get(element_id)
        if elem is None or not elem.is_gateway:
            return None
        st = (elem.sub_type or "").lower()
        if st == GatewaySubType.EXCLUSIVE.value.lower():
            return "XOR"
        if st == GatewaySubType.PARALLEL.value.lower():
            return "AND"
        if st == GatewaySubType.INCLUSIVE.value.lower():
            return "OR"
        return None

    def gateway_role(self, element_id: str) -> GatewayRole:
        """Classify a gateway as SPLIT / JOIN / MIXED / PASSTHROUGH by degree."""
        nin = self.in_degree(element_id)
        nout = self.out_degree(element_id)
        if nin >= 2 and nout >= 2:
            return GatewayRole.MIXED
        if nin == 1 and nout >= 2:
            return GatewayRole.SPLIT
        if nin >= 2 and nout == 1:
            return GatewayRole.JOIN
        return GatewayRole.PASSTHROUGH

    def classify_gateway(self, element_id: str) -> str:
        """
        Map a gateway to the PetriNet-style vocabulary so BPMN and PNML verdicts
        share the same labels:
          ExclusiveDecision / ExclusiveMerge / ParallelFork / ParallelJoin /
          Mixed / IntermediateEvent / Unknown
        """
        elem = self.elements.get(element_id)
        if elem is None or not elem.is_gateway:
            return "Unknown"
        role = self.gateway_role(element_id)
        kind = self.gateway_kind(element_id)
        if role == GatewayRole.MIXED:
            return "Mixed"
        if role == GatewayRole.PASSTHROUGH:
            return "IntermediateEvent"
        if kind == "XOR":
            return "ExclusiveDecision" if role == GatewayRole.SPLIT else "ExclusiveMerge"
        if kind == "AND":
            return "ParallelFork" if role == GatewayRole.SPLIT else "ParallelJoin"
        if kind == "OR":
            return "InclusiveDecision" if role == GatewayRole.SPLIT else "InclusiveMerge"
        # Unknown subtype: still report split/join generically
        if role == GatewayRole.SPLIT:
            return "ExclusiveDecision"
        if role == GatewayRole.JOIN:
            return "ExclusiveMerge"
        return "Unknown"

    def same_pool(self, source_id: str, target_id: str) -> bool:
        """True if both elements belong to the same pool/process."""
        s = self.elements.get(source_id)
        t = self.elements.get(target_id)
        if s is None or t is None:
            return True  # cannot prove cross-pool → assume same pool
        sp = s.pool_process_ref
        tp = t.pool_process_ref
        if sp is None and tp is None:
            return True  # single-pool model without explicit participant
        return sp == tp

    # ----- cycle detection -------------------------------------------------

    def find_cycles(self) -> List[List[str]]:
        """
        Detect cycles over the element-level sequence-flow graph using DFS.
        Returns a list of cycles (each a list of element ids, closing node repeated).
        """
        adj: Dict[str, List[str]] = {
            eid: [s.id for s in self.successors(eid)] for eid in self.elements
        }
        cycles: List[List[str]] = []
        visited = set()
        stack: List[str] = []
        on_stack = set()

        def dfs(node: str):
            visited.add(node)
            stack.append(node)
            on_stack.add(node)
            for nb in adj.get(node, []):
                if nb not in visited:
                    dfs(nb)
                elif nb in on_stack:
                    idx = stack.index(nb)
                    cycles.append(stack[idx:] + [nb])
            stack.pop()
            on_stack.discard(node)

        for n in list(self.elements.keys()):
            if n not in visited:
                dfs(n)

        # de-duplicate by node set
        unique: List[List[str]] = []
        seen = []
        for c in cycles:
            key = frozenset(c[:-1])
            if key and key not in seen:
                seen.append(key)
                unique.append(c)
        return unique

    def can_reach_end(self, start_id: str, blocked: Optional[set] = None) -> bool:
        """BFS: can an end event be reached from ``start_id`` (optionally avoiding
        the ``blocked`` node set, used to test exits that leave a cycle)."""
        from collections import deque
        blocked = blocked or set()
        q = deque([start_id])
        seen = {start_id}
        while q:
            cur = q.popleft()
            elem = self.elements.get(cur)
            if elem is not None and elem.type == ElementType.END_EVENT:
                return True
            for s in self.successors(cur):
                if s.id not in seen and s.id not in blocked:
                    seen.add(s.id)
                    q.append(s.id)
        return False

    # ----- split/join convergence (for Resource Deadlock mismatch) ---------

    def _reachable_join_gateways(self, start_id: str, max_depth: int = 60) -> Dict[str, int]:
        """
        Forward-BFS from ``start_id`` collecting JOIN/MIXED gateways reachable,
        mapped to their shortest depth. Traversal does **not** stop at a join
        (so an outer closing join is also found), but each node is visited once.
        """
        from collections import deque
        result: Dict[str, int] = {}
        q = deque([(start_id, 0)])
        seen = set()
        while q:
            cur, d = q.popleft()
            if cur in seen or d > max_depth:
                continue
            seen.add(cur)
            elem = self.elements.get(cur)
            if elem is not None and elem.is_gateway and \
                    self.gateway_role(cur) in (GatewayRole.JOIN, GatewayRole.MIXED):
                if cur not in result:
                    result[cur] = d
            for s in self.successors(cur):
                q.append((s.id, d + 1))
        return result

    def find_closing_gateway(self, split_id: str, max_depth: int = 60) -> Optional[str]:
        """
        Find the gateway that closes ``split_id`` (the convergence point of its
        branches), respecting nesting.

        A split's branches each run forward; the closing gateway is the
        JOIN/MIXED gateway reached by **at least 2** branches, picked as the
        **closest** such convergence (smallest summed depth). Returns ``None`` if
        the branches never re-converge (→ Incomplete Path).
        """
        from collections import defaultdict
        branches = self.successors(split_id)
        if len(branches) < 2:
            return None

        reach_count: Dict[str, int] = defaultdict(int)
        reach_depth: Dict[str, int] = defaultdict(int)
        for b in branches:
            for gid, d in self._reachable_join_gateways(b.id, max_depth).items():
                if gid == split_id:
                    continue
                reach_count[gid] += 1
                reach_depth[gid] += d

        candidates = [(gid, reach_depth[gid]) for gid, c in reach_count.items() if c >= 2]
        if not candidates:
            return None
        candidates.sort(key=lambda x: x[1])  # closest convergence first
        return candidates[0][0]
