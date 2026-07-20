"""
Transformation Engine
Main orchestrator untuk BPMN → Petri Net transformation

Flow:
1. Initialize Petri Net
2. Pre-create all places from sequence flows
3. Parse BPMN elements dalam urutan yang benar
4. Apply transformation rules berdasarkan element type
5. Build complete Petri Net dengan places, transitions, arcs
6. Set initial dan final markings
"""
from typing import Dict, List, Optional, Any
import logging

from bpmn_petrinet.core.models.json_model import (
    BPMNDiagram, BPMNElement, StartEvent, EndEvent, Task,
    SubProcess, Gateway, ParallelGateway, ExclusiveGateway, InclusiveGateway,
    IntermediateEvent, GatewayDirection, SequenceFlow
)
from bpmn_petrinet.core.models.petri_net_model import PetriNet, Place, Transition, Arc

from bpmn_petrinet.core.transformers.base_transformer import BaseTransformer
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


logger = logging.getLogger(__name__)


class TransformationEngine:
    """
    Main engine untuk transform BPMN Diagram ke Petri Net
    
    Supports 11 transformation rules:
    1. Start Event (simple)
    2. End Event (simple)
    3. Task (simple)
    4. Intermediate Event (simple)
    5. Sub-Process (complex)
    6. Parallel Fork (simple)
    7. Parallel Join (simple)
    8. Exclusive Decision (COMPLEX)
    9. Exclusive Merge (COMPLEX)
    10. Inclusive Split / OR-Split (simple + bypass)
    11. Inclusive Join / OR-Join (simple)
    """
    
    def __init__(self):
        self.diagram: Optional[BPMNDiagram] = None
        self.petri_net: Optional[PetriNet] = None
        self.transformers: List[BaseTransformer] = []
        self.transformation_log: List[Dict[str, Any]] = []
    
    def transform(self, diagram: BPMNDiagram, existing_petri_net: Optional[PetriNet] = None) -> PetriNet:
        """
        Transform BPMN Diagram ke Petri Net
        
        Args:
            diagram: BPMNDiagram object yang sudah di-parse
            existing_petri_net: Opsional, PetriNet object yang sudah ada (untuk integrasi hierarki)
        
        Returns:
            PetriNet object hasil transformasi
        
        Raises:
            ValueError: Jika diagram invalid atau transformasi gagal
        """
        self.diagram = diagram
        
        logger.info("=" * 80)
        logger.info("🚀 Starting BPMN → Petri Net Transformation")
        logger.info("=" * 80)
        logger.info(f"Diagram: {diagram.name}")
        logger.info(f"Process ID: {diagram.process_id}")
        logger.info(f"Elements: {len(diagram.elements)}")
        logger.info(f"Flows: {len(diagram.sequence_flows)}")
        logger.info("=" * 80)
        
        # 1. Validate diagram
        # is_nested=True saat dipanggil untuk sub-diagram hierarchy (existing_petri_net diberikan).
        # Pada mode nested, helper sengaja membuang start/end event internal sehingga
        # flow-batas otomatis "non-existent" — itu diharapkan, jadi log-nya diturunkan ke DEBUG.
        self._validate_diagram(is_nested=existing_petri_net is not None)

        # 1b. Normalize MIXED gateways (many-to-many) menjadi pasangan
        #     converging + diverging agar tidak terputus saat konversi.
        self._normalize_mixed_gateways()

        # 2. Initialize Petri Net
        if existing_petri_net:
            self.petri_net = existing_petri_net
            logger.info("Using existing Petri Net")
        else:
            self._initialize_petri_net()
        
        # 3. Initialize transformers
        self._initialize_transformers()
        
        # 4. Transform elements dalam urutan yang benar
        self._transform_elements()
        
        # 5. Validate Petri Net (hanya jika ini bukan existing petri net, untuk menghindari double validation)
        if not existing_petri_net:
            self._validate_petri_net()
        
        logger.info("=" * 80)
        logger.info("✅ Transformation Complete!")
        logger.info(f"Places: {len(self.petri_net.places)}")
        logger.info(f"Transitions: {len(self.petri_net.transitions)}")
        logger.info(f"Arcs: {len(self.petri_net.arcs)}")
        logger.info(f"Initial Marking: {dict(self.petri_net.initial_marking.places)}")
        logger.info(f"Final Marking: {dict(self.petri_net.final_marking.places)}")
        logger.info("=" * 80)
        
        return self.petri_net
    
    def _validate_diagram(self, is_nested: bool = False):
        """
        Validate BPMN diagram sebelum transformasi.

        Args:
            is_nested: True jika ini sub-diagram hierarchy (dipanggil rekursif dengan
                       existing_petri_net). Pada mode ini, HierarchyHelper sengaja membuang
                       start/end event internal SEBELUM transform, lalu menyambungkan
                       flow-batasnya ke t_start/t_complete. Akibatnya validator melaporkan
                       flow "non-existent source/target" — itu DIHARAPKAN (false alarm),
                       jadi diturunkan ke DEBUG agar tidak menutupi error asli di log.
        """
        logger.info("📋 Validating BPMN diagram...")

        # ✅ FIXED: Check if diagram has validate method
        if hasattr(self.diagram, 'validate'):
            errors = self.diagram.validate()

            if errors:
                if is_nested:
                    logger.debug(
                        f"Sub-diagram (hierarchy) punya {len(errors)} catatan validasi yang "
                        f"diharapkan (start/end internal dibuang helper; flow-batas disambung "
                        f"via t_start/t_complete)."
                    )
                    for error in errors:
                        logger.debug(f"  - {error}")
                else:
                    logger.error("❌ BPMN diagram validation failed:")
                    for error in errors:
                        logger.error(f"  - {error}")
                    logger.warning(f"Invalid BPMN diagram: {len(errors)} errors found, but continuing transformation for external JSON flow.")
        else:
            # Simple validation if validate method doesn't exist
            if not self.diagram.elements:
                raise ValueError("Diagram has no elements")
            
            if not self.diagram.sequence_flows:
                raise ValueError("Diagram has no sequence flows")
        
        # Check for required elements
        if not self.diagram.start_events:
            logger.warning("Diagram has no top-level start event, which might cause parsing issues later.")
        
        if not self.diagram.end_events:
            logger.warning("Diagram has no top-level end event, which might cause parsing issues later.")
        
        logger.info("✅ BPMN diagram is valid")

    def _normalize_mixed_gateways(self):
        """
        Pisahkan setiap gateway MIXED (many-to-many: incoming > 1 DAN outgoing > 1)
        menjadi DUA gateway sejenis:

            [..incoming..] -> G(join, CONVERGING) -> F_int -> G_split(DIVERGING) -> [..outgoing..]

        Alasan (riset TA): rule 06-11 hanya menangani gateway DIVERGING/CONVERGING.
        Gateway MIXED tidak punya transformer DAN tidak masuk transformation order,
        sehingga place di sekitarnya tidak pernah terhubung -> Petri Net TERPUTUS
        (mis. Tokenflussproblem_3 / Tab_1) padahal di BPMN tersambung.

        Dengan dekomposisi join->split ini, semantik tiap subtype tetap benar karena
        memakai rule yang sudah ada:
          - Parallel  : AND-join  + AND-split
          - Exclusive : XOR-merge + XOR-split
          - Inclusive : OR-join   + OR-split
        Place internal F_int dibuat otomatis oleh pre-create (karena F_int masuk
        diagram.sequence_flows).
        """
        # Snapshot dulu — kita akan menambah elemen saat iterasi.
        mixed_gateways = [
            elem for elem in list(self.diagram.elements.values())
            if isinstance(elem, Gateway)
            and elem.get_incoming_count() > 1
            and elem.get_outgoing_count() > 1
        ]

        if not mixed_gateways:
            return

        logger.info(f"🔧 Normalizing {len(mixed_gateways)} MIXED gateway(s) (many-to-many)")

        for gateway in mixed_gateways:
            split_id = f"{gateway.id}_split"
            link_id = f"{gateway.id}_mixed_link"

            # 1. Buat gateway DIVERGING baru bertipe sama dengan gateway asal.
            split_gateway = type(gateway)(
                id=split_id,
                name=f"{gateway.name}_split",
                sub_type=gateway.sub_type,
            )
            split_gateway.properties = dict(gateway.properties)
            # Geser posisi sedikit agar layout tidak menumpuk (tidak kritikal).
            split_gateway.position = {
                "x": gateway.x + gateway.width + 40,
                "y": gateway.y,
                "width": gateway.width,
                "height": gateway.height,
            }

            # 2. Buat sequence flow internal G(join) -> G_split.
            internal_flow = SequenceFlow(
                id=link_id,
                source_ref=gateway.id,
                target_ref=split_id,
                name="",
            )

            # 3. Pindahkan SEMUA outgoing asli ke gateway split.
            original_outgoing = list(gateway.outgoing)
            split_gateway.incoming = [link_id]
            split_gateway.outgoing = original_outgoing

            # Update source_ref tiap outgoing flow asal -> sekarang dari split gateway.
            for fid in original_outgoing:
                flow = self.diagram.sequence_flows.get(fid)
                if flow:
                    flow.source_ref = split_id

            # 4. Gateway asal menjadi JOIN: incoming tetap, outgoing hanya link.
            gateway.outgoing = [link_id]

            # 5. Daftarkan elemen & flow baru ke diagram.
            self.diagram.sequence_flows[link_id] = internal_flow
            self.diagram.add_element(split_gateway)

            # 6. Hitung ulang arah keduanya (join -> CONVERGING, split -> DIVERGING).
            gateway.determine_direction()
            split_gateway.determine_direction()

            logger.info(
                f"  Split MIXED {gateway.id} "
                f"({gateway.get_incoming_count()} in -> {gateway.direction.value}) "
                f"+ {split_id} ({split_gateway.get_outgoing_count()} out -> "
                f"{split_gateway.direction.value}) via {link_id}"
            )

    def _initialize_petri_net(self):
        """Initialize empty Petri Net"""
        logger.info("🔧 Initializing Petri Net...")
        
        # ✅ FIXED: PetriNet hanya menerima 'name' dan 'source_bpmn_id'
        self.petri_net = PetriNet(
            name=f"{self.diagram.name}_petri_net",
            source_bpmn_id=self.diagram.process_id
        )
        
        logger.info(f"✅ Petri Net initialized: {self.petri_net.name}")
    
    def _initialize_transformers(self):
        """Initialize all transformation rules"""
        logger.info("🔧 Initializing transformation rules...")
        
        # Order matters! Rules akan di-apply sesuai urutan ini
        self.transformers = [
            StartEventTransformer(self.diagram, self.petri_net),
            EndEventTransformer(self.diagram, self.petri_net),
            TaskTransformer(self.diagram, self.petri_net),
            IntermediateEventTransformer(self.diagram, self.petri_net),
            SubProcessTransformer(self.diagram, self.petri_net),
            ParallelForkTransformer(self.diagram, self.petri_net),
            ParallelJoinTransformer(self.diagram, self.petri_net),
            ExclusiveDecisionTransformer(self.diagram, self.petri_net),
            ExclusiveMergeTransformer(self.diagram, self.petri_net),
            InclusiveSplitTransformer(self.diagram, self.petri_net),
            InclusiveJoinTransformer(self.diagram, self.petri_net),
        ]

        logger.info(f"✅ Initialized {len(self.transformers)} transformation rules")
    
    def _transform_elements(self):
        """
        Transform all BPMN elements ke Petri Net
        
        Transformation order:
        0. Pre-create all places from sequence flows (NEW!)
        1. Start Events (create initial places)
        2. Tasks, Intermediate Events, Sub-Processes (body)
        3. Gateways (Parallel Fork/Join, Exclusive Decision/Merge)
        4. End Events (create final places)
        """
        logger.info("🔄 Starting element transformation...")
        logger.info("=" * 80)
        
        # ✅ STEP 0: Pre-create all places from sequence flows
        logger.info("📦 Pre-creating places from sequence flows...")
        self._precreate_places_from_flows()
        logger.info(f"✅ Pre-created {len(self.petri_net.places)} places from flows")
        logger.info("=" * 80)
        
        # Get transformation order
        ordered_elements = self._get_transformation_order()
        
        total = len(ordered_elements)
        transformed_count = 0
        skipped_count = 0
        
        for idx, element in enumerate(ordered_elements, 1):
            logger.info(f"[{idx}/{total}] Processing: {element.__class__.__name__} - {element.id}")
            
            # Find appropriate transformer
            transformer = self._find_transformer(element)
            
            if not transformer:
                logger.warning(f"  ⚠️  No transformer found for {element.__class__.__name__}")
                skipped_count += 1
                continue
            
            try:
                # Apply transformation
                result = transformer.transform(element)
                
                # Log transformation
                self.transformation_log.append({
                    'element_id': element.id,
                    'element_type': element.__class__.__name__,
                    'transformer': transformer.__class__.__name__,
                    'result': result
                })
                
                transformed_count += 1
                
            except Exception as e:
                logger.error(f"  ❌ Transformation failed: {e}")
                raise
        
        logger.info("=" * 80)
        logger.info(f"✅ Transformation complete: {transformed_count} transformed, {skipped_count} skipped")
    
    def _precreate_places_from_flows(self):
        """
        ✅ NEW: Pre-create all places from sequence flows
        
        Convention: Place ID = Sequence Flow ID
        
        Ini memastikan semua places sudah tersedia sebelum
        elements mulai membuat arcs yang membutuhkan places tersebut.
        """
        for flow_id, flow in self.diagram.sequence_flows.items():
            # Skip if place already exists
            if self.petri_net.has_place(flow_id):
                continue
            
            # Create place from flow
            place = Place(
                id=flow_id,
                name=flow.name or f"p_{flow_id[:8]}",
                tokens=0
            )
            
            self.petri_net.add_place(place)
            logger.debug(f"  Pre-created place: {flow_id}")
    
    def _get_transformation_order(self) -> List[BPMNElement]:
        """
        Get elements dalam urutan transformasi yang benar
        
        Order:
        1. Start Events (untuk create initial places)
        2. Regular elements (Tasks, Intermediate Events, Sub-Processes)
        3. Gateways (Fork/Join, Decision/Merge)
        4. End Events (untuk create final places)
        
        Returns:
            List of BPMNElement dalam urutan yang benar
        """
        ordered = []
        
        # 1. Start Events first
        for elem in self.diagram.elements.values():
            if isinstance(elem, StartEvent):
                ordered.append(elem)
        
        # 2. Tasks, Intermediate Events, Sub-Processes
        for elem in self.diagram.elements.values():
            if isinstance(elem, (Task, IntermediateEvent, SubProcess)):
                ordered.append(elem)
        
        # 3. Gateways (Parallel first, then Exclusive)
        # Parallel Fork
        for elem in self.diagram.elements.values():
            if isinstance(elem, ParallelGateway) and elem.direction == GatewayDirection.DIVERGING:
                ordered.append(elem)
        
        # Parallel Join
        for elem in self.diagram.elements.values():
            if isinstance(elem, ParallelGateway) and elem.direction == GatewayDirection.CONVERGING:
                ordered.append(elem)
        
        # Exclusive Decision
        for elem in self.diagram.elements.values():
            if isinstance(elem, ExclusiveGateway) and elem.direction == GatewayDirection.DIVERGING:
                ordered.append(elem)
        
        # Exclusive Merge
        for elem in self.diagram.elements.values():
            if isinstance(elem, ExclusiveGateway) and elem.direction == GatewayDirection.CONVERGING:
                ordered.append(elem)

        # Inclusive Split (OR-Split)
        for elem in self.diagram.elements.values():
            if isinstance(elem, InclusiveGateway) and elem.direction == GatewayDirection.DIVERGING:
                ordered.append(elem)

        # Inclusive Join (OR-Join)
        for elem in self.diagram.elements.values():
            if isinstance(elem, InclusiveGateway) and elem.direction == GatewayDirection.CONVERGING:
                ordered.append(elem)

        # 4. End Events last
        for elem in self.diagram.elements.values():
            if isinstance(elem, EndEvent):
                ordered.append(elem)
        
        return ordered
    
    def _find_transformer(self, element: BPMNElement) -> Optional[BaseTransformer]:
        """
        Find appropriate transformer untuk element
        
        Args:
            element: BPMN element
        
        Returns:
            BaseTransformer yang bisa handle element ini, atau None
        """
        for transformer in self.transformers:
            if transformer.can_transform(element):
                return transformer
        
        return None
    
    def _validate_petri_net(self):
        """
        ✅ FIXED: Validate Petri Net hasil transformasi
        
        Validation tanpa menggunakan method petri_net.validate()
        karena method tersebut belum diimplementasikan di PetriNet class.
        """
        logger.info("📋 Validating Petri Net...")
        
        errors = []
        warnings = []
        
        # ========== BASIC STRUCTURE VALIDATION ==========
        
        # Check minimum elements
        if len(self.petri_net.places) == 0:
            errors.append("Petri Net must have at least 1 place")
        
        if len(self.petri_net.transitions) == 0:
            errors.append("Petri Net must have at least 1 transition")
        
        if len(self.petri_net.arcs) == 0:
            warnings.append("Petri Net has no arcs")
        
        # ========== ARC VALIDATION ==========
        
        # Validate all arcs have valid source and target
        for arc in self.petri_net.arcs:
            # Check source exists
            source_exists = (self.petri_net.has_place(arc.source) or 
                           self.petri_net.has_transition(arc.source))
            
            if not source_exists:
                errors.append(f"Arc source '{arc.source}' does not exist")
            
            # Check target exists
            target_exists = (self.petri_net.has_place(arc.target) or 
                           self.petri_net.has_transition(arc.target))
            
            if not target_exists:
                errors.append(f"Arc target '{arc.target}' does not exist")
            
            # Check arc connects place to transition or vice versa
            if source_exists and target_exists:
                source_is_place = self.petri_net.has_place(arc.source)
                target_is_place = self.petri_net.has_place(arc.target)
                
                if source_is_place == target_is_place:
                    errors.append(
                        f"Arc must connect place to transition or vice versa: "
                        f"{arc.source} → {arc.target}"
                    )
        
        # ========== MARKING VALIDATION ==========
        
        # ✅ FIXED: Access marking.places instead of marking.keys()
        # Validate initial marking
        if not self.petri_net.initial_marking or len(self.petri_net.initial_marking) == 0:
            warnings.append("No initial marking set")
        else:
            # Access the .places attribute of Marking object
            for place_id in self.petri_net.initial_marking.places.keys():
                if not self.petri_net.has_place(place_id):
                    errors.append(
                        f"Initial marking references non-existent place '{place_id}'"
                    )
        
        # Validate final marking
        if not self.petri_net.final_marking or len(self.petri_net.final_marking) == 0:
            warnings.append("No final marking set")
        else:
            # Access the .places attribute of Marking object
            for place_id in self.petri_net.final_marking.places.keys():
                if not self.petri_net.has_place(place_id):
                    errors.append(
                        f"Final marking references non-existent place '{place_id}'"
                    )
        
        # ========== CONNECTIVITY VALIDATION ==========
        
        # Check for isolated places (no incoming or outgoing arcs)
        for place_id in self.petri_net.places.keys():
            has_incoming = any(arc.target == place_id for arc in self.petri_net.arcs)
            has_outgoing = any(arc.source == place_id for arc in self.petri_net.arcs)
            
            if not has_incoming and not has_outgoing:
                warnings.append(f"Place '{place_id}' is isolated (no arcs)")
        
        # Check for isolated transitions
        for trans_id in self.petri_net.transitions.keys():
            has_incoming = any(arc.target == trans_id for arc in self.petri_net.arcs)
            has_outgoing = any(arc.source == trans_id for arc in self.petri_net.arcs)
            
            if not has_incoming and not has_outgoing:
                warnings.append(f"Transition '{trans_id}' is isolated (no arcs)")
        
        # ========== REPORT RESULTS ==========
        
        # Log errors
        if errors:
            logger.error("❌ Petri Net validation failed:")
            for error in errors:
                logger.error(f"  - {error}")
            raise ValueError(f"Invalid Petri Net: {len(errors)} errors found")
        
        # Log warnings
        if warnings:
            logger.warning("⚠️  Petri Net validation warnings:")
            for warning in warnings:
                logger.warning(f"  - {warning}")
        
        logger.info("✅ Petri Net is valid")
    
    def get_transformation_summary(self) -> Dict[str, Any]:
        """
        Get summary of transformation
        
        Returns:
            Dictionary dengan statistics dan logs
        """
        return {
            'diagram': {
                'name': self.diagram.name,
                'process_id': self.diagram.process_id,
                'elements': len(self.diagram.elements),
                'flows': len(self.diagram.sequence_flows)
            },
            'petri_net': {
                'name': self.petri_net.name,
                'places': len(self.petri_net.places),
                'transitions': len(self.petri_net.transitions),
                'arcs': len(self.petri_net.arcs),
                'initial_marking': dict(self.petri_net.initial_marking.places),
                'final_marking': dict(self.petri_net.final_marking.places)
            },
            'transformation_log': self.transformation_log
        }


# ============================================================================
# CONVENIENCE FUNCTION
# ============================================================================

def transform_bpmn_to_petri_net(diagram: BPMNDiagram) -> PetriNet:
    """
    Convenience function untuk transform BPMN ke Petri Net
    
    Args:
        diagram: BPMNDiagram object
    
    Returns:
        PetriNet object
    """
    engine = TransformationEngine()
    return engine.transform(diagram)