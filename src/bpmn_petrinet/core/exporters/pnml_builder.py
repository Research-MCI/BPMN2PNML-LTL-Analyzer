"""
PNML Builder
Helper untuk build XML structure sesuai PNML format
Supports both WITH and WITHOUT graphics modes
"""
from typing import Tuple, Optional, Dict, Any, List
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom import minidom

from .pnml_constants import (
    DEFAULT_PLACE_DIMENSION,
    DEFAULT_TRANSITION_DIMENSION,
    DEFAULT_POSITION
)


class PNMLBuilder:
    """
    Helper class untuk build PNML XML structure
    Supports both WITH and WITHOUT graphics
    """
    
    @staticmethod
    def create_pnml_root(pnml_type: str, pnml_id: str) -> Element:
        """
        Create root PNML element
        
        Args:
            pnml_type: Type URL untuk Petri Net
            pnml_id: PNML ID
        
        Returns:
            Root Element
        """
        return Element('pnml', attrib={
            'type': pnml_type,
            'id': pnml_id
        })
    
    @staticmethod
    def create_net_element(parent: Element) -> Element:
        """Create <net> element"""
        return SubElement(parent, 'net')
    
    @staticmethod
    def create_place_element(
        parent: Element,
        place_id: str,
        name: str = "",
        tokens: int = 0,
        position: Optional[Tuple[float, float]] = None,
        dimension: Optional[Tuple[int, int]] = None
    ) -> Element:
        """
        Create <place> element with all sub-elements
        
        Args:
            parent: Parent Element
            place_id: Place ID
            name: Place name (for display)
            tokens: Initial token count
            position: (x, y) position - None untuk NO graphics mode
            dimension: (width, height) dimension - None untuk NO graphics mode
        
        Returns:
            Place Element
        """
        place = SubElement(parent, 'place', attrib={'id': place_id})
        
        # <name>
        name_elem = SubElement(place, 'name')
        text_elem = SubElement(name_elem, 'text')
        text_elem.text = name
        
        # <name><graphics> - only if position is provided
        if position is not None:
            graphics_elem = SubElement(name_elem, 'graphics')
            position_elem = SubElement(graphics_elem, 'position', attrib={
                'x': str(position[0]),
                'y': str(position[1])
            })
        
        # <graphics> for place - only if position is provided
        if position is not None:
            if dimension is None:
                dimension = DEFAULT_PLACE_DIMENSION
            
            place_graphics = SubElement(place, 'graphics')
            SubElement(place_graphics, 'position', attrib={
                'x': str(position[0]),
                'y': str(position[1])
            })
            SubElement(place_graphics, 'dimension', attrib={
                'x': str(dimension[0]),
                'y': str(dimension[1])
            })
        
        # <initialMarking>
        marking_elem = SubElement(place, 'initialMarking')
        marking_text = SubElement(marking_elem, 'text')
        marking_text.text = str(tokens)
        
        return place
    
    @staticmethod
    def create_transition_element(
        parent: Element,
        transition_id: str,
        label: Optional[str] = None,
        position: Optional[Tuple[float, float]] = None,
        dimension: Optional[Tuple[int, int]] = None
    ) -> Element:
        """
        Create <transition> element with all sub-elements
        
        Args:
            parent: Parent Element
            transition_id: Transition ID
            label: Transition label (None untuk silent)
            position: (x, y) position - None untuk NO graphics mode
            dimension: (width, height) dimension - None untuk NO graphics mode
        
        Returns:
            Transition Element
        """
        transition = SubElement(parent, 'transition', attrib={'id': transition_id})
        
        # <name> (only if labeled transition)
        if label:
            name_elem = SubElement(transition, 'name')
            text_elem = SubElement(name_elem, 'text')
            text_elem.text = label
            
            # <name><graphics> - only if position is provided
            if position is not None:
                graphics_elem = SubElement(name_elem, 'graphics')
                position_elem = SubElement(graphics_elem, 'position', attrib={
                    'x': str(position[0]),
                    'y': str(position[1])
                })
        
        # <graphics> for transition - only if position is provided
        if position is not None:
            if dimension is None:
                dimension = DEFAULT_TRANSITION_DIMENSION
            
            transition_graphics = SubElement(transition, 'graphics')
            SubElement(transition_graphics, 'position', attrib={
                'x': str(position[0]),
                'y': str(position[1])
            })
            SubElement(transition_graphics, 'dimension', attrib={
                'x': str(dimension[0]),
                'y': str(dimension[1])
            })
        
        return transition
    
    @staticmethod
    def create_arc_element(
        parent: Element,
        arc_id: str,
        source_id: str,
        target_id: str
    ) -> Element:
        """
        Create <arc> element
        
        Args:
            parent: Parent Element
            arc_id: Arc ID
            source_id: Source element ID
            target_id: Target element ID
        
        Returns:
            Arc Element
        """
        arc = SubElement(parent, 'arc', attrib={
            'id': arc_id,
            'source': source_id,
            'target': target_id
        })
        return arc
    
    @staticmethod
    def prettify_xml(elem: Element) -> str:
        """
        Prettify XML element untuk human-readable output
        
        Args:
            elem: XML Element
        
        Returns:
            Formatted XML string
        """
        rough_string = tostring(elem, encoding='utf-8')
        reparsed = minidom.parseString(rough_string)
        return reparsed.toprettyxml(indent="  ", encoding='UTF-8').decode('utf-8')
    
    @staticmethod
    def create_arc_element_with_waypoints(
        parent: Element,
        arc_id: str,
        source_id: str,
        target_id: str,
        waypoints: List[Tuple[float, float]]
    ) -> Element:
        """
        Create <arc> element with waypoints for diagonal connections
        
        Args:
            parent: Parent Element
            arc_id: Arc ID
            source_id: Source element ID
            target_id: Target element ID
            waypoints: List of (x, y) waypoint positions
        
        Returns:
            Arc Element
        """
        arc = SubElement(parent, 'arc', attrib={
            'id': arc_id,
            'source': source_id,
            'target': target_id
        })
        
        # Add waypoints
        if waypoints:
            graphics = SubElement(arc, 'graphics')
            for x, y in waypoints:
                position = SubElement(graphics, 'position', attrib={
                    'x': str(int(x)),
                    'y': str(int(y))
                })
        
        return arc