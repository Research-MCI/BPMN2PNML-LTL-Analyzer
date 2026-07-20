"""
BPMN Rule 2: Resource Deadlock (convergence / context-aware).

A genuine mismatch is detected **at the matched split/join convergence point**
(balanced-parenthesis semantics), NOT by globally counting gateway types:

- Invalid Path Mismatch : a gateway that is both split and join (MIXED).
- XOR-AND / AND-XOR Mismatch (and OR variants): a SPLIT whose branches re-converge
  at a JOIN of a **different** ``subType`` — e.g. XOR split closed by AND join.
- Incomplete Path : a SPLIT whose branches never re-converge to a common join.

Why convergence (not counting): a model can have **balanced** gateway counts yet
still be wrong (e.g. XOR-split→AND-join AND AND-fork→XOR-merge — counts balance,
both pairs mismatched). Counting misses that; convergence catches it.

Formula (corrected, see hasil_temuan.md / PRD 02 §5):
    □(splitGateway → ⋀ᵢ (pathᵢ → ♢joinGateway))   ∧   □(¬(splitGateway ∧ joinGateway))
"""

from typing import List
import logging

from bpmn_ltl.core.models import BpmnGraph, ValidationError, ErrorType, ErrorSeverity
from bpmn_ltl.core.models.bpmn import GatewayRole
from .base_rule import BaseBpmnRule

logger = logging.getLogger(__name__)

# subType kind -> (split label, join label)
_KIND_NAMES = {
    "XOR": ("ExclusiveDecision", "ExclusiveMerge"),
    "AND": ("ParallelFork", "ParallelJoin"),
    "OR": ("InclusiveDecision", "InclusiveMerge"),
}

# Per-pair (split_kind, join_kind) explanation of WHY the cross-type convergence
# is a resource deadlock. Covers all 6 off-diagonal pairs of {XOR, AND, OR}.
# Diagonal pairs (XOR-XOR, AND-AND, OR-OR) are correct and never reported.
_MISMATCH_EXPLAIN = {
    ("XOR", "AND"): ("XOR split hanya menghasilkan 1 token, tetapi AND join menunggu seluruh cabang "
                     "terisi → token tertahan, deadlock."),
    ("AND", "XOR"): ("AND split menghasilkan token di semua cabang, sedangkan XOR join hanya "
                     "mengonsumsi satu → sisa token tertahan selamanya."),
    ("OR", "AND"): ("OR split dapat mengaktifkan hanya sebagian cabang, tetapi AND join menunggu "
                    "seluruh cabang → bila ada cabang tak aktif, AND join menunggu selamanya, deadlock."),
    ("AND", "OR"): ("AND split mengaktifkan semua cabang, tetapi OR join menentukan sinkronisasi dari "
                    "cabang aktif OR split pasangannya — tanpa itu, jumlah cabang aktif ambigu → "
                    "sinkronisasi keliru."),
    ("XOR", "OR"): ("XOR split hanya mengaktifkan satu cabang, sedangkan OR join dapat menanti cabang "
                    "lain yang tak pernah diaktifkan → menunggu cabang tak-aktif, deadlock."),
    ("OR", "XOR"): ("OR split dapat menghasilkan lebih dari satu token, sedangkan XOR join meneruskan "
                    "tiap token tanpa sinkronisasi → token berlipat di hilir."),
}


class BpmnResourceDeadlockRule(BaseBpmnRule):
    def get_rule_name(self) -> str:
        return "Resource Deadlock"

    def get_formula(self) -> str:
        return "□(splitGateway → ⋀ᵢ (pathᵢ → ♢joinGateway)) ∧ □(¬(splitGateway ∧ joinGateway))"

    def analyze(self, graph: BpmnGraph) -> List[ValidationError]:
        errors: List[ValidationError] = []
        counts = {k: {"split": 0, "join": 0} for k in _KIND_NAMES}

        for gw in graph.gateways():
            role = graph.gateway_role(gw.id)

            if role == GatewayRole.MIXED:
                # gateway that is split AND join at once
                errors.append(self._mixed_error(gw, graph))
                continue

            kind = graph.gateway_kind(gw.id) or "XOR"
            if role == GatewayRole.JOIN:
                if kind in counts:
                    counts[kind]["join"] += 1
                continue
            if role != GatewayRole.SPLIT:
                continue

            # --- split: count it, then check its closing join by convergence ---
            if kind in counts:
                counts[kind]["split"] += 1

            closing_id = graph.find_closing_gateway(gw.id)
            if closing_id is None:
                # branches never re-converge to a common join
                errors.append(self._incomplete_path_error(gw, kind, graph))
                continue

            join_kind = graph.gateway_kind(closing_id) or "XOR"
            if join_kind != kind:
                errors.append(self._mismatch_error(gw, closing_id, kind, join_kind, graph))

        # --- per-kind balance: every split must have its own matching join ---
        for kind in _KIND_NAMES:
            s, j = counts[kind]["split"], counts[kind]["join"]
            if s != j:
                errors.append(self._imbalance_error(kind, s, j, graph))

        logger.info(f"BPMN Resource Deadlock found {len(errors)} error(s)")
        return errors

    # ----- error builders --------------------------------------------------

    def _mixed_error(self, gw, graph: BpmnGraph) -> ValidationError:
        return ValidationError(
            error_type=ErrorType.RESOURCE_DEADLOCK,
            description=(
                f"Resource Deadlock (Invalid Path Mismatch): gateway {gw.id} berperan sebagai split "
                f"DAN join sekaligus ({graph.in_degree(gw.id)} masuk, {graph.out_degree(gw.id)} keluar), "
                f"melanggar □(¬(splitGateway ∧ joinGateway))."
            ),
            element_type="gateway",
            element_name="Invalid Path Mismatch",
            element_id=gw.id,
            diagram_id=f"ResourceDeadlock_Mixed_{gw.id[:8]}",
            affected_elements=[gw.id],
            rule_formula=self.formula,
            severity=ErrorSeverity.CRITICAL,
            metadata={
                "sub_type": "Invalid Path Mismatch",
                "in_degree": graph.in_degree(gw.id),
                "out_degree": graph.out_degree(gw.id),
                "gateway_kind": graph.gateway_kind(gw.id),
                "representation": "bpmn",
            },
        )

    def _mismatch_error(self, split, closing_id, split_kind, join_kind,
                        graph: BpmnGraph) -> ValidationError:
        split_name = _KIND_NAMES.get(split_kind, ("Split", "Join"))[0]
        join_name = _KIND_NAMES.get(join_kind, ("Split", "Join"))[1]
        sub_type = f"{split_kind}-{join_kind} Mismatch"
        why = _MISMATCH_EXPLAIN.get(
            (split_kind, join_kind),
            "Split dan join bertipe berbeda di titik konvergensi → token tertahan / tak tersinkronisasi.",
        )
        return ValidationError(
            error_type=ErrorType.RESOURCE_DEADLOCK,
            description=(
                f"Resource Deadlock ({sub_type}): {split_name} ({split.id}) menutup di {join_name} "
                f"({closing_id}) yang bertipe berbeda. {why}"
            ),
            element_type="gateway",
            element_name=f"{split_name} → {join_name}",
            element_id=split.id,
            diagram_id=f"ResourceDeadlock_{split_kind}{join_kind}_{split.id[:8]}",
            affected_elements=[split.id, closing_id],
            rule_formula=self.formula,
            severity=ErrorSeverity.CRITICAL,
            metadata={
                "sub_type": sub_type,
                "split_id": split.id,
                "split_kind": split_kind,
                "join_id": closing_id,
                "join_kind": join_kind,
                "representation": "bpmn",
            },
        )

    def _imbalance_error(self, kind, splits, joins, graph: BpmnGraph) -> ValidationError:
        split_name, join_name = _KIND_NAMES.get(kind, ("Split", "Join"))
        missing = abs(splits - joins)
        lacking = join_name if splits > joins else split_name
        return ValidationError(
            error_type=ErrorType.RESOURCE_DEADLOCK,
            description=(
                f"Resource Deadlock (Gateway Imbalance): gateway {kind} tidak seimbang — {splits} "
                f"{split_name} vs {joins} {join_name}. Kurang {missing} {lacking}; setiap split harus "
                f"punya join {kind} yang bersesuaian."
            ),
            element_type="gateway",
            element_name=f"{kind} imbalance",
            element_id=f"{kind}_imbalance",
            diagram_id=f"ResourceDeadlock_Imbalance_{kind}",
            affected_elements=[g.id for g in graph.gateways() if graph.gateway_kind(g.id) == kind],
            rule_formula=self.formula,
            severity=ErrorSeverity.CRITICAL,
            metadata={
                "sub_type": "Gateway Imbalance",
                "gateway_kind": kind,
                "split_count": splits,
                "join_count": joins,
                "missing_count": missing,
                "representation": "bpmn",
            },
        )

    def _incomplete_path_error(self, split, split_kind, graph: BpmnGraph) -> ValidationError:
        split_name = _KIND_NAMES.get(split_kind, ("Split", "Join"))[0]
        return ValidationError(
            error_type=ErrorType.RESOURCE_DEADLOCK,
            description=(
                f"Resource Deadlock (Incomplete Path): {split_name} ({split.id}) memiliki cabang yang "
                f"tidak pernah bertemu kembali di satu join yang bersesuaian, sehingga jalur dari split "
                f"tidak pasti mencapai join (□(splitGateway → ⋀ᵢ (pathᵢ → ♢joinGateway)) dilanggar)."
            ),
            element_type="gateway",
            element_name=f"{split_name} (Incomplete Path)",
            element_id=split.id,
            diagram_id=f"ResourceDeadlock_Incomplete_{split.id[:8]}",
            affected_elements=[split.id],
            rule_formula=self.formula,
            severity=ErrorSeverity.CRITICAL,
            metadata={
                "sub_type": "Incomplete Path",
                "split_id": split.id,
                "split_kind": split_kind,
                "representation": "bpmn",
            },
        )
