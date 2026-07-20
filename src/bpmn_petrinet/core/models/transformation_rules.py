"""
Transformation Rules - 9 Aturan Transformasi BPMN to Petri Net
Berdasarkan standar yang telah dianalisis dan diverifikasi
"""
from enum import Enum
from typing import Dict, Any, List


class TransformationPattern(Enum):
    """Pattern transformasi untuk setiap aturan"""
    START_EVENT = "start_event"
    END_EVENT = "end_event"
    TASK = "task"
    INTERMEDIATE_EVENT = "intermediate_event"
    SUB_PROCESS = "sub_process"
    PARALLEL_FORK = "parallel_fork"
    PARALLEL_JOIN = "parallel_join"
    EXCLUSIVE_DECISION = "exclusive_decision"
    EXCLUSIVE_MERGE = "exclusive_merge"


# ============================================================================
# 9 ATURAN TRANSFORMASI BPMN TO PETRI NET (FINAL & VERIFIED)
# ============================================================================

TRANSFORMATION_RULES: Dict[str, Dict[str, Any]] = {
    # ========== RULE #1: START EVENT ==========
    "START_EVENT": {
        "rule_number": 1,
        "pattern": TransformationPattern.START_EVENT,
        "description": "Start Event -> Initial Place + Transition + Output Place",
        "formula": "P(s) [token=1] -> t(start_id) -> P(start_id, next)",
        "components": {
            "places": 2,  # Initial place + output place
            "transitions": 1,  # Start transition
            "silent_transitions": False
        },
        "naming": {
            "initial_place": "start_p_{process_id}",
            "transition": "{start_event_id}",
            "output_place": "{outgoing_flow_id}"
        },
        "notes": "Initial place memiliki token=1, menggunakan process_id untuk naming",
        "example": {
            "bpmn": "<startEvent id='start_1'/>",
            "petri_net": "start_p_proc1 [1] -> start_1 -> flow_1"
        }
    },
    
    # ========== RULE #2: END EVENT ==========
    "END_EVENT": {
        "rule_number": 2,
        "pattern": TransformationPattern.END_EVENT,
        "description": "End Event -> Input Place + Transition + Final Place",
        "formula": "P(prev, end_id) -> t(end_id) -> P(e)",
        "components": {
            "places": 2,  # Input place + final place
            "transitions": 1,  # End transition
            "silent_transitions": False
        },
        "naming": {
            "input_place": "{incoming_flow_id}",
            "transition": "{end_event_id}",
            "final_place": "end_p_{process_id}"
        },
        "notes": "Final place sebagai final marking, menggunakan process_id untuk naming",
        "example": {
            "bpmn": "<endEvent id='end_1'/>",
            "petri_net": "flow_n -> end_1 -> end_p_proc1"
        }
    },
    
    # ========== RULE #3: TASK (SIMPLE) ==========
    "TASK": {
        "rule_number": 3,
        "pattern": TransformationPattern.TASK,
        "description": "Task -> Input Place + Transition + Output Place (SIMPLE)",
        "formula": "P(prev, task) -> t(task_id, 'Task Name') -> P(task, next)",
        "components": {
            "places": 2,  # Input + output
            "transitions": 1,  # Task transition with label
            "silent_transitions": False
        },
        "naming": {
            "input_place": "{incoming_flow_id}",
            "transition": "{task_id}",
            "transition_label": "{task_name}",
            "output_place": "{outgoing_flow_id}"
        },
        "notes": "Transition memiliki label (task name), bukan silent transition",
        "example": {
            "bpmn": "<task id='task_1' name='Process Data'/>",
            "petri_net": "flow_1 -> task_1 ['Process Data'] -> flow_2"
        }
    },
    
    # ========== RULE #4: INTERMEDIATE EVENT ==========
    "INTERMEDIATE_EVENT": {
        "rule_number": 4,
        "pattern": TransformationPattern.INTERMEDIATE_EVENT,
        "description": "Intermediate Event -> Input Place + Transition (silent) + Output Place",
        "formula": "P(prev, event) -> t(event_id) [τ] -> P(event, next)",
        "components": {
            "places": 2,  # Input + output
            "transitions": 1,  # Silent transition
            "silent_transitions": True  # tau transition
        },
        "naming": {
            "input_place": "{incoming_flow_id}",
            "transition": "{event_id}",
            "output_place": "{outgoing_flow_id}"
        },
        "notes": "Struktur sama dengan Task, tapi transition SILENT (no label)",
        "example": {
            "bpmn": "<intermediateThrowEvent id='event_1'/>",
            "petri_net": "flow_1 -> event_1 [τ] -> flow_2"
        }
    },
    
    # ========== RULE #5: SUB-PROCESS ==========
    "SUB_PROCESS": {
        "rule_number": 5,
        "pattern": TransformationPattern.SUB_PROCESS,
        "description": "Sub-Process -> Input + Start Trans + Internal + Complete Trans + Output (COMPLEX)",
        "formula": "P(prev, SP) -> t_start -> P_internal -> t_complete -> P(SP, next)",
        "components": {
            "places": 3,  # Input + internal + output
            "transitions": 2,  # Start + complete transitions
            "silent_transitions": False  # Both have labels
        },
        "naming": {
            "input_place": "{incoming_flow_id}",
            "start_transition": "{subprocess_id}_start",
            "start_transition_label": "{subprocess_name} Start",
            "internal_place": "{subprocess_id}_pt",
            "complete_transition": "{subprocess_id}_complete",
            "complete_transition_label": "{subprocess_name} Complete",
            "output_place": "{outgoing_flow_id}"
        },
        "notes": "Butuh 2 transitions (start & complete) untuk represent sub-process lifecycle",
        "example": {
            "bpmn": "<callActivity id='sp_1' name='Sub Process'/>",
            "petri_net": "flow_1 -> sp_1_start -> sp_1_pt -> sp_1_complete -> flow_2"
        }
    },
    
    # ========== RULE #6: PARALLEL GATEWAY FORK (AND-SPLIT) ==========
    "PARALLEL_FORK": {
        "rule_number": 6,
        "pattern": TransformationPattern.PARALLEL_FORK,
        "description": "Parallel Gateway Fork -> Input + Silent Trans + Multiple Outputs (SIMPLE)",
        "formula": "P(prev, fork) -> t(fork_id) [τ] -> P(fork, out1), P(fork, out2), ...",
        "components": {
            "places": "1 + n",  # 1 input + n outputs
            "transitions": 1,  # 1 silent transition
            "silent_transitions": True
        },
        "naming": {
            "input_place": "{incoming_flow_id}",
            "transition": "{fork_id}",
            "output_places": "{outgoing_flow_1_id}, {outgoing_flow_2_id}, ..."
        },
        "notes": "SIMPLE structure - langsung split ke multiple places, ALL paths execute",
        "example": {
            "bpmn": "<parallelGateway id='fork_1' direction='Diverging'/>",
            "petri_net": "flow_1 -> fork_1 [τ] -> flow_2, flow_3"
        }
    },
    
    # ========== RULE #7: PARALLEL GATEWAY JOIN (AND-JOIN) ==========
    "PARALLEL_JOIN": {
        "rule_number": 7,
        "pattern": TransformationPattern.PARALLEL_JOIN,
        "description": "Parallel Gateway Join -> Multiple Inputs + Silent Trans + Output (SIMPLE)",
        "formula": "P(in1, join), P(in2, join), ... -> t(join_id) [τ] -> P(join, next)",
        "components": {
            "places": "n + 1",  # n inputs + 1 output
            "transitions": 1,  # 1 silent transition (waits for ALL)
            "silent_transitions": True
        },
        "naming": {
            "input_places": "{incoming_flow_1_id}, {incoming_flow_2_id}, ...",
            "transition": "{join_id}",
            "output_place": "{outgoing_flow_id}"
        },
        "notes": "SIMPLE structure - wait for ALL inputs before firing",
        "example": {
            "bpmn": "<parallelGateway id='join_1' direction='Converging'/>",
            "petri_net": "flow_2, flow_3 -> join_1 [τ] -> flow_4"
        }
    },
    
    # ========== RULE #8: EXCLUSIVE GATEWAY DECISION (XOR-SPLIT) ==========
    "EXCLUSIVE_DECISION": {
        "rule_number": 8,
        "pattern": TransformationPattern.EXCLUSIVE_DECISION,
        "description": "Exclusive Gateway Decision -> Input + N Choice Trans + N Chosen Places (COMPLEX)",
        "formula": "P(prev, decision) -> t_choice_1 [τ] -> P_chosen_1 -> ...",
        "components": {
            "places": "1 + n",  # 1 input + n intermediate places
            "transitions": "n",  # n silent transitions (one per branch)
            "silent_transitions": True
        },
        "naming": {
            "input_place": "{incoming_flow_id}",
            "choice_transitions": "{next_element_1_id}_middle_split, {next_element_2_id}_middle_split, ...",
            "chosen_places": "{next_element_1_id}_end_split, {next_element_2_id}_end_split, ...",
            "choice_labels": "{next_element_1_name} Choosing, {next_element_2_name} Choosing, ...",
            "chosen_labels": "{next_element_1_name} Chosen, {next_element_2_name} Chosen, ..."
        },
        "notes": "COMPLEX - butuh intermediate places untuk represent choice, ONE path chosen",
        "arcs_pattern": [
            "input_place -> {element_id}_middle_split",
            "{element_id}_middle_split -> {element_id}_end_split",
            "{element_id}_end_split -> {element_id} (next element transition)"
        ],
        "example": {
            "bpmn": "<exclusiveGateway id='decision_1' direction='Diverging'/>",
            "petri_net": "flow_1 -> task_a_middle_split -> task_a_end_split -> task_a"
        }
    },
    
    # ========== RULE #9: EXCLUSIVE GATEWAY MERGE (XOR-JOIN) ==========
    "EXCLUSIVE_MERGE": {
        "rule_number": 9,
        "pattern": TransformationPattern.EXCLUSIVE_MERGE,
        "description": "Exclusive Gateway Merge -> N Choosing Places + N Chosen Trans + Merge Place (COMPLEX)",
        "formula": "P_choosing_1 -> t_chosen_1 [τ] -> P(merge, next)",
        "components": {
            "places": "n + 1",  # n intermediate places + 1 merge place
            "transitions": "n",  # n silent transitions (one per incoming)
            "silent_transitions": True
        },
        "naming": {
            "choosing_places": "{prev_element_1_id}_middle_join, {prev_element_2_id}_middle_join, ...",
            "chosen_transitions": "{prev_element_1_id}_end_join, {prev_element_2_id}_end_join, ...",
            "merge_place": "{merge_gateway_id}",
            "choosing_labels": "{prev_element_1_name} Choosing, {prev_element_2_name} Choosing, ...",
            "chosen_labels": "{prev_element_1_name} Chosen, {prev_element_2_name} Chosen, ..."
        },
        "notes": "COMPLEX - butuh intermediate places for each incoming, ONE path arrives",
        "arcs_pattern": [
            "{prev_element_id} (transition) -> {prev_element_id}_middle_join",
            "{prev_element_id}_middle_join -> {prev_element_id}_end_join",
            "{prev_element_id}_end_join -> merge_place"
        ],
        "example": {
            "bpmn": "<exclusiveGateway id='merge_1' direction='Converging'/>",
            "petri_net": "task_a -> task_a_middle_join -> task_a_end_join -> merge_1"
        }
    }
}


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def get_transformation_rule(
    element_type: str,
    direction: str = None,
    is_subprocess: bool = False
) -> Dict[str, Any]:
    """
    Dapatkan aturan transformasi untuk elemen BPMN
    
    Args:
        element_type: Tipe elemen BPMN (START_EVENT, TASK, dll)
        direction: Arah gateway (DIVERGING/CONVERGING) untuk gateway
        is_subprocess: Flag untuk membedakan Task vs Sub-Process
    
    Returns:
        Dictionary berisi aturan transformasi
    
    Examples:
        >>> get_transformation_rule("TASK")
        >>> get_transformation_rule("TASK", is_subprocess=True)
        >>> get_transformation_rule("PARALLEL_GATEWAY", direction="DIVERGING")
        >>> get_transformation_rule("EXCLUSIVE_GATEWAY", direction="CONVERGING")
    """
    # Handle Task vs Sub-Process
    if element_type == "TASK":
        if is_subprocess:
            return TRANSFORMATION_RULES["SUB_PROCESS"]
        else:
            return TRANSFORMATION_RULES["TASK"]
    
    # Handle Parallel Gateway (AND gateway)
    elif element_type == "PARALLEL_GATEWAY":
        if direction == "DIVERGING":
            return TRANSFORMATION_RULES["PARALLEL_FORK"]
        elif direction == "CONVERGING":
            return TRANSFORMATION_RULES["PARALLEL_JOIN"]
    
    # Handle Exclusive Gateway (XOR gateway)
    elif element_type == "EXCLUSIVE_GATEWAY":
        if direction == "DIVERGING":
            return TRANSFORMATION_RULES["EXCLUSIVE_DECISION"]
        elif direction == "CONVERGING":
            return TRANSFORMATION_RULES["EXCLUSIVE_MERGE"]
    
    # Handle Intermediate Events
    elif element_type == "INTERMEDIATE_EVENT":
        return TRANSFORMATION_RULES["INTERMEDIATE_EVENT"]
    
    # Default cases
    return TRANSFORMATION_RULES.get(element_type, {})


def get_all_rules() -> Dict[str, Dict[str, Any]]:
    """
    Dapatkan semua aturan transformasi
    
    Returns:
        Dictionary berisi semua 9 aturan transformasi
    """
    return TRANSFORMATION_RULES


def get_rules_by_pattern(pattern: TransformationPattern) -> Dict[str, Any]:
    """
    Dapatkan aturan berdasarkan pattern
    
    Args:
        pattern: TransformationPattern enum
    
    Returns:
        Dictionary berisi aturan untuk pattern tersebut
    """
    for rule in TRANSFORMATION_RULES.values():
        if rule["pattern"] == pattern:
            return rule
    return {}


def get_rule_summary() -> str:
    """
    Dapatkan ringkasan semua aturan dalam format readable
    
    Returns:
        String berisi ringkasan semua aturan
    """
    summary = "=" * 100 + "\n"
    summary += "9 ATURAN TRANSFORMASI BPMN TO PETRI NET\n"
    summary += "=" * 100 + "\n\n"
    
    for key, rule in TRANSFORMATION_RULES.items():
        rule_num = rule["rule_number"]
        summary += f"RULE #{rule_num}: {rule['description']}\n"
        summary += f"  Formula: {rule['formula']}\n"
        summary += f"  Components: {rule['components']['places']} places, "
        summary += f"{rule['components']['transitions']} transition(s)\n"
        summary += f"  Silent: {'Yes (τ)' if rule['components']['silent_transitions'] else 'No'}\n"
        summary += f"  Notes: {rule['notes']}\n\n"
    
    return summary


def validate_transformation(
    element_type: str,
    place_count: int,
    transition_count: int,
    direction: str = None
) -> bool:
    """
    Validasi apakah transformasi sesuai dengan aturan
    
    Args:
        element_type: Tipe elemen BPMN
        place_count: Jumlah places yang dihasilkan
        transition_count: Jumlah transitions yang dihasilkan
        direction: Arah gateway (optional)
    
    Returns:
        True jika valid, False jika tidak
    """
    rule = get_transformation_rule(element_type, direction)
    if not rule:
        return False
    
    expected_places = rule["components"]["places"]
    expected_transitions = rule["components"]["transitions"]
    
    # Handle dynamic counts (e.g., "1 + n", "n")
    if isinstance(expected_places, str):
        return True  # Cannot validate dynamic counts
    
    if isinstance(expected_transitions, str):
        return True  # Cannot validate dynamic counts
    
    return (place_count == expected_places and 
            transition_count == expected_transitions)


# ============================================================================
# NAMING CONVENTIONS
# ============================================================================

NAMING_CONVENTIONS = {
    "place_prefix": "P",
    "transition_prefix": "t",
    "silent_transition_label": "τ",  # tau (invisible/silent)
    "place_format": "P({source},{target})",
    "transition_format": "t({element})",
    "internal_place_format": "{element}_pt",  # For sub-process internal place
    "separator": ",",
    
    # Special naming
    "start_place": "start_p_{process_id}",
    "end_place": "end_p_{process_id}",
    
    # Gateway-specific (Exclusive only)
    "exclusive_middle_split": "{element_id}_middle_split",
    "exclusive_end_split": "{element_id}_end_split",
    "exclusive_middle_join": "{element_id}_middle_join",
    "exclusive_end_join": "{element_id}_end_join",
    
    # Sub-process specific
    "subprocess_start": "{subprocess_id}_start",
    "subprocess_complete": "{subprocess_id}_complete",
    "subprocess_internal": "{subprocess_id}_pt"
}


# ============================================================================
# ELEMENT TYPE MAPPING
# ============================================================================

ELEMENT_TYPE_MAP = {
    "startEvent": "START_EVENT",
    "endEvent": "END_EVENT",
    "task": "TASK",
    "userTask": "TASK",
    "serviceTask": "TASK",
    "manualTask": "TASK",
    "scriptTask": "TASK",
    "businessRuleTask": "TASK",
    "sendTask": "TASK",
    "receiveTask": "TASK",
    "subProcess": "SUB_PROCESS",
    "callActivity": "SUB_PROCESS",
    "intermediateCatchEvent": "INTERMEDIATE_EVENT",
    "intermediateThrowEvent": "INTERMEDIATE_EVENT",
    "boundaryEvent": "INTERMEDIATE_EVENT",
    "parallelGateway": "PARALLEL_GATEWAY",
    "exclusiveGateway": "EXCLUSIVE_GATEWAY",
    "inclusiveGateway": "EXCLUSIVE_GATEWAY"  # Treat inclusive as exclusive for now
}


# ============================================================================
# GATEWAY DIRECTION MAPPING
# ============================================================================

GATEWAY_DIRECTION_MAP = {
    "DIVERGING": "DIVERGING",
    "CONVERGING": "CONVERGING",
    "MIXED": "MIXED",
    "UNSPECIFIED": "UNSPECIFIED"
}


# ============================================================================
# VALIDATION RULES
# ============================================================================

VALIDATION_RULES = {
    "min_places": 1,
    "min_transitions": 1,
    "place_tokens_range": (0, float('inf')),
    "arc_weight_range": (1, float('inf')),
    "require_initial_marking": True,
    "require_final_marking": True,
    "silent_transition_label": None,  # Silent transitions have no label
    "max_incoming_arcs": float('inf'),
    "max_outgoing_arcs": float('inf')
}


# ============================================================================
# EXPORT FORMAT CONSTANTS
# ============================================================================

EXPORT_FORMATS = {
    "PNML": "pnml",  # Petri Net Markup Language (XML-based)
    "DOT": "dot",    # GraphViz DOT format
    "JSON": "json",  # JSON format for web/API
    "PNG": "png"     # Image format for visualization
}


# ============================================================================
# PNML SPECIFIC CONSTANTS
# ============================================================================

PNML_CONSTANTS = {
    "namespace": "http://www.pnml.org/version-2009/grammar/pnml",
    "petri_net_type": "http://www.informatik.hu-berlin.de/top/pntd/ptNetb",
    "version": "1.0",
    "encoding": "UTF-8",
    "pnml_id": "noID",
    "comment": "PLEASE DO NOT EDIT THIS FILE\nCreated with IIMLab's BPMN to Petri Net Converter",
    
    # Graphics defaults
    "default_place_dimension": (40, 40),
    "default_transition_dimension": (40, 40),
    "default_position": (0, 0),
    
    # PM4PY compatibility
    "prom_tool": "ProM",
    "prom_version": "6.4",
    "invisible_activity": "$invisible$"
}


# ============================================================================
# MAIN EXECUTION (for testing)
# ============================================================================

if __name__ == "__main__":
    # Print rule summary when running this file directly
    print(get_rule_summary())
    
    # Test rule retrieval
    print("\n" + "=" * 100)
    print("TESTING RULE RETRIEVAL")
    print("=" * 100 + "\n")
    
    # Test 1: Get Task rule
    task_rule = get_transformation_rule("TASK")
    print(f"Task Rule: {task_rule['description']}")
    
    # Test 2: Get Sub-Process rule
    sp_rule = get_transformation_rule("TASK", is_subprocess=True)
    print(f"Sub-Process Rule: {sp_rule['description']}")
    
    # Test 3: Get Parallel Fork rule
    fork_rule = get_transformation_rule("PARALLEL_GATEWAY", direction="DIVERGING")
    print(f"Parallel Fork Rule: {fork_rule['description']}")
    
    # Test 4: Get Exclusive Decision rule
    decision_rule = get_transformation_rule("EXCLUSIVE_GATEWAY", direction="DIVERGING")
    print(f"Exclusive Decision Rule: {decision_rule['description']}")
    
    print("\n✅ All rules loaded successfully!")