"""
Transformers Module
BPMN (JSON model) → Petri Net Transformation

Exports:
- TransformationEngine: Main orchestrator
- transform_bpmn_to_petri_net: Convenience function
- All 11 transformation rules (Rule 1-11, dari json_rules)
- Helpers (Naming, Gateway, Layout, Hierarchy)
"""

from bpmn_petrinet.core.transformers.transformation_engine import (
    TransformationEngine,
    transform_bpmn_to_petri_net
)

from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer

# Import all rules (json_rules — jalur aktif yang dipakai engine)
from bpmn_petrinet.core.transformers.json_rules.rule_01_start_event import StartEventTransformer
from bpmn_petrinet.core.transformers.json_rules.rule_02_end_event import EndEventTransformer
from bpmn_petrinet.core.transformers.json_rules.rule_03_task import TaskTransformer
from bpmn_petrinet.core.transformers.json_rules.rule_04_intermediate_event import IntermediateEventTransformer
from bpmn_petrinet.core.transformers.json_rules.rule_05_subprocess import SubProcessTransformer
from bpmn_petrinet.core.transformers.json_rules.rule_06_parallel_fork import ParallelForkTransformer
from bpmn_petrinet.core.transformers.json_rules.rule_07_parallel_join import ParallelJoinTransformer
from bpmn_petrinet.core.transformers.json_rules.rule_08_exclusive_decision import ExclusiveDecisionTransformer
from bpmn_petrinet.core.transformers.json_rules.rule_09_exclusive_merge import ExclusiveMergeTransformer
from bpmn_petrinet.core.transformers.json_rules.rule_10_inclusive_split import InclusiveSplitTransformer
from bpmn_petrinet.core.transformers.json_rules.rule_11_inclusive_join import InclusiveJoinTransformer

# Import helpers
from bpmn_petrinet.core.transformers.helpers.naming_helper import NamingHelper
from bpmn_petrinet.core.transformers.helpers.gateway_helper import GatewayHelper
from bpmn_petrinet.core.transformers.helpers.hierarchy_helper import HierarchyHelper
from .helpers import LayoutHelper


__all__ = [
    # Main engine
    'TransformationEngine',
    'transform_bpmn_to_petri_net',

    # Base
    'BaseTransformer',

    # Rules (11 transformers)
    'StartEventTransformer',
    'EndEventTransformer',
    'TaskTransformer',
    'IntermediateEventTransformer',
    'SubProcessTransformer',
    'ParallelForkTransformer',
    'ParallelJoinTransformer',
    'ExclusiveDecisionTransformer',
    'ExclusiveMergeTransformer',
    'InclusiveSplitTransformer',
    'InclusiveJoinTransformer',

    # Helpers
    'NamingHelper',
    'GatewayHelper',
    'HierarchyHelper',
    'LayoutHelper',
]
