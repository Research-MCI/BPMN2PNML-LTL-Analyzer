import logging
import copy
from typing import Optional, Dict

from bpmn_petrinet.core.models.petri_net_model import PetriNet, Arc
from bpmn_petrinet.core.models.json_model.diagram import BPMNDiagram

logger = logging.getLogger(__name__)


class HierarchyHelper:
    """
    Helper untuk menangani rekursi dan pemetaan ID pada BPMN Subprocess Hierarchy.
    """

    @staticmethod
    def prefix_hierarchy_ids(hierarchy: dict, prefix: str) -> dict:
        """
        Menambahkan prefix pada semua ID di dalam hierarchy untuk mencegah ID collision.
        """
        data = copy.deepcopy(hierarchy)
        
        def process_element(elem):
            if "id" in elem:
                elem["id"] = f"{prefix}{elem['id']}"
            if "incoming" in elem:
                elem["incoming"] = [f"{prefix}{f}" for f in elem["incoming"]]
            if "outgoing" in elem:
                elem["outgoing"] = [f"{prefix}{f}" for f in elem["outgoing"]]
            if "properties" in elem:
                props = elem["properties"]
                for prop in ["pool_processRef", "lane_id", "processRef"]:
                    if props.get(prop):
                        props[prop] = f"{prefix}{props[prop]}"

        # process flowObjects
        flow_objects = data.get("flowObjects") or data.get("flowobjects") or {}
        for category, elements in flow_objects.items():
            for elem in elements:
                process_element(elem)

        # process connector
        connector = data.get("connector") or data.get("Connector") or {}
        sequence_flows = connector.get("sequenceFlows") or connector.get("sequenceflows") or []
        for flow in sequence_flows:
            process_element(flow)

        # process swimlanes
        swimlanes = data.get("swimlanes") or data.get("Swimlanes") or {}
        if isinstance(swimlanes, dict):
            pools = swimlanes.get("pools", [])
            for pool in pools:
                process_element(pool)
                if pool.get("processRef"):
                    pool["processRef"] = f"{prefix}{pool['processRef']}"
            lanes = swimlanes.get("lanes", [])
            for lane in lanes:
                process_element(lane)

        return data

    @staticmethod
    def integrate_hierarchy(
        subprocess_element, 
        petri_net: PetriNet, 
        t_start_id: str, 
        t_complete_id: str
    ) -> bool:
        """
        Integrate subprocess hierarchy into the existing petri net.
        Returns True if hierarchy was found and processed, False otherwise.
        """
        hierarchy_data = subprocess_element.hierarchy
        if not hierarchy_data:
            return False
            
        # Check if flowObjects has anything
        flow_objects = hierarchy_data.get("flowObjects") or hierarchy_data.get("flowobjects") or {}
        has_elements = any(len(elements) > 0 for elements in flow_objects.values())
        if not has_elements:
            return False
            
        logger.info(f"Processing hierarchy for subprocess {subprocess_element.id}")
        prefix = f"{subprocess_element.id}_"
        prefixed_data = HierarchyHelper.prefix_hierarchy_ids(hierarchy_data, prefix)
        
        # Build Diagram
        sub_diagram = BPMNDiagram.from_json(prefixed_data)
        
        # Identify main start and end events (assumed to be the first ones found)
        main_start_id = sub_diagram.start_events[0] if sub_diagram.start_events else None
        main_end_id = sub_diagram.end_events[0] if sub_diagram.end_events else None
        
        flows_out_from_start = []
        if main_start_id:
            flows_out_from_start = [f.id for f in sub_diagram.get_outgoing_flows(main_start_id)]
            sub_diagram.elements.pop(main_start_id, None)
            sub_diagram.start_events.remove(main_start_id)
            logger.debug(f"Removed main start event {main_start_id} from sub-diagram")
            
        flows_in_to_end = []
        if main_end_id:
            flows_in_to_end = [f.id for f in sub_diagram.get_incoming_flows(main_end_id)]
            sub_diagram.elements.pop(main_end_id, None)
            sub_diagram.end_events.remove(main_end_id)
            logger.debug(f"Removed main end event {main_end_id} from sub-diagram")
            
        # We need to import locally to avoid circular dependencies
        from bpmn_petrinet.core.transformers.transformation_engine import TransformationEngine
        
        # Transform the sub_diagram into the existing petri_net
        engine = TransformationEngine()
        engine.transform(sub_diagram, existing_petri_net=petri_net)
        
        # Connect t_start to the places of flows_out_from_start
        for flow_id in flows_out_from_start:
            # Place ID is the flow_id
            arc_id = f"{t_start_id}{flow_id}"
            if not any(a.get_id() == arc_id for a in petri_net.arcs):
                petri_net.add_arc(source=t_start_id, target=flow_id)
                logger.debug(f"Connected t_start to internal place: {arc_id}")
            
        # Connect the places of flows_in_to_end to t_complete
        for flow_id in flows_in_to_end:
            arc_id = f"{flow_id}{t_complete_id}"
            if not any(a.get_id() == arc_id for a in petri_net.arcs):
                petri_net.add_arc(source=flow_id, target=t_complete_id)
                logger.debug(f"Connected internal place to t_complete: {arc_id}")
            
        return True
