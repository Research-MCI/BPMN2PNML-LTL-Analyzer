"""
Layout Helper
Helper untuk transfer dan calculate layout dari BPMN ke Petri Net

Features:
- Extract layout dari BPMN element metadata
- Calculate positioning untuk Petri Net elements
- Support multiple positioning strategies
- Maintain spatial relationships
"""
import logging
from typing import Dict, Tuple, Optional, List

logger = logging.getLogger(__name__)


class LayoutHelper:
    """
    Helper class untuk handle layout calculations
    
    Positioning Strategy:
    - Places positioned relative to BPMN element
    - Transitions inherit BPMN element position
    - Maintain left-to-right flow direction
    - Avoid overlapping when possible
    """
    
    # ============================================================================
    # CONSTANTS
    # ============================================================================
    
    # Default dimensions
    PLACE_WIDTH = 40
    PLACE_HEIGHT = 40
    TRANSITION_WIDTH = 40
    TRANSITION_HEIGHT = 40
    
    # Positioning offsets (relative to BPMN element)
    PLACE_OFFSET_LEFT = 60      # Place positioned left of element
    PLACE_OFFSET_RIGHT = 60     # Place positioned right of element
    PLACE_OFFSET_TOP = 60       # Place positioned above element
    PLACE_OFFSET_BOTTOM = 60    # Place positioned below element
    
    # Gateway-specific offsets
    GATEWAY_SPLIT_VERTICAL_SPACING = 80    # Vertical spacing for parallel paths
    GATEWAY_JOIN_VERTICAL_SPACING = 80     # Vertical spacing when joining
    
    # Fallback positioning (when no BPMN layout available)
    FALLBACK_START_X = 100
    FALLBACK_START_Y = 100
    FALLBACK_HORIZONTAL_SPACING = 150
    FALLBACK_VERTICAL_SPACING = 100
    
    # ============================================================================
    # LAYOUT EXTRACTION
    # ============================================================================
    
    @staticmethod
    def extract_bpmn_layout(bpmn_element) -> Optional[Dict]:
        """
        Extract layout info dari BPMN element.

        Mendukung dua skema:
        1. Model baru (json_model): element.position = {x, y, width, height}
        2. Model lama (fallback): element.metadata['graphics'] = {x, y, width, height}

        Args:
            bpmn_element: BPMN element (Task, Event, Gateway, etc.)

        Returns:
            {'x': float, 'y': float, 'width': float, 'height': float} or None
        """
        # --- Skema baru: position langsung di element ---
        if hasattr(bpmn_element, 'position') and isinstance(bpmn_element.position, dict):
            pos = bpmn_element.position
            if pos.get('width', 0) > 0 or pos.get('height', 0) > 0:
                graphics = {
                    'x': float(pos.get('x', 0)),
                    'y': float(pos.get('y', 0)),
                    'width': float(pos.get('width', 0)),
                    'height': float(pos.get('height', 0)),
                }
                logger.debug(f"   Layout extracted from {bpmn_element.id}: "
                            f"({graphics['x']:.1f}, {graphics['y']:.1f})")
                return graphics

        # --- Fallback: metadata['graphics'] (model lama) ---
        if hasattr(bpmn_element, 'metadata') and 'graphics' in bpmn_element.metadata:
            graphics = bpmn_element.metadata['graphics']
            logger.debug(f"   Layout extracted (legacy) from {bpmn_element.id}: "
                        f"({graphics['x']:.1f}, {graphics['y']:.1f})")
            return graphics

        logger.debug(f"   No layout info for {bpmn_element.id} - will use fallback")
        return None

    @staticmethod
    def has_layout(bpmn_element) -> bool:
        """Check if BPMN element has layout information"""
        # Cek skema baru
        if hasattr(bpmn_element, 'position') and isinstance(bpmn_element.position, dict):
            pos = bpmn_element.position
            if pos.get('width', 0) > 0 or pos.get('height', 0) > 0:
                return True
        # Cek skema lama
        return (hasattr(bpmn_element, 'metadata') and
                'graphics' in bpmn_element.metadata)
    
    # ============================================================================
    # PLACE POSITIONING
    # ============================================================================
    
    @staticmethod
    def calculate_place_position_left(
        element_x: float,
        element_y: float,
        element_height: float
    ) -> Tuple[float, float]:
        """
        Calculate place position LEFT of BPMN element
        
        Place will be centered vertically relative to element
        
        Args:
            element_x: X position of BPMN element
            element_y: Y position of BPMN element  
            element_height: Height of BPMN element
        
        Returns:
            (x, y) position for place
        """
        place_x = element_x - LayoutHelper.PLACE_OFFSET_LEFT
        place_y = element_y + (element_height / 2) - (LayoutHelper.PLACE_HEIGHT / 2)
        
        return (place_x, place_y)
    
    @staticmethod
    def calculate_place_position_right(
        element_x: float,
        element_y: float,
        element_width: float,
        element_height: float
    ) -> Tuple[float, float]:
        """
        Calculate place position RIGHT of BPMN element
        
        Args:
            element_x: X position of BPMN element
            element_y: Y position of BPMN element
            element_width: Width of BPMN element
            element_height: Height of BPMN element
        
        Returns:
            (x, y) position for place
        """
        place_x = element_x + element_width + LayoutHelper.PLACE_OFFSET_RIGHT
        place_y = element_y + (element_height / 2) - (LayoutHelper.PLACE_HEIGHT / 2)
        
        return (place_x, place_y)
    
    @staticmethod
    def calculate_place_position_center(
        element_x: float,
        element_y: float,
        element_width: float,
        element_height: float
    ) -> Tuple[float, float]:
        """
        Calculate place position at CENTER of BPMN element
        
        Useful for start/end events or when place represents the element itself
        """
        place_x = element_x + (element_width / 2) - (LayoutHelper.PLACE_WIDTH / 2)
        place_y = element_y + (element_height / 2) - (LayoutHelper.PLACE_HEIGHT / 2)
        
        return (place_x, place_y)
    
    @staticmethod
    def calculate_place_position_top(
        element_x: float,
        element_y: float,
        element_width: float
    ) -> Tuple[float, float]:
        """
        Calculate place position ABOVE BPMN element
        
        Useful for gateway splits (parallel paths)
        """
        place_x = element_x + (element_width / 2) - (LayoutHelper.PLACE_WIDTH / 2)
        place_y = element_y - LayoutHelper.PLACE_OFFSET_TOP
        
        return (place_x, place_y)
    
    @staticmethod
    def calculate_place_position_bottom(
        element_x: float,
        element_y: float,
        element_width: float,
        element_height: float
    ) -> Tuple[float, float]:
        """
        Calculate place position BELOW BPMN element
        
        Useful for gateway splits (parallel paths)
        """
        place_x = element_x + (element_width / 2) - (LayoutHelper.PLACE_WIDTH / 2)
        place_y = element_y + element_height + LayoutHelper.PLACE_OFFSET_BOTTOM
        
        return (place_x, place_y)
    
    @staticmethod
    def calculate_place_position_with_offset(
        element_x: float,
        element_y: float,
        element_width: float,
        element_height: float,
        horizontal_offset: float,
        vertical_offset: float
    ) -> Tuple[float, float]:
        """
        Calculate place position with custom offset
        
        Useful for complex gateway patterns with multiple branches
        
        Args:
            element_x, element_y: Element position
            element_width, element_height: Element dimensions
            horizontal_offset: Offset in X direction (positive = right, negative = left)
            vertical_offset: Offset in Y direction (positive = down, negative = up)
        
        Returns:
            (x, y) position for place
        """
        # Start from element center
        center_x = element_x + (element_width / 2)
        center_y = element_y + (element_height / 2)
        
        # Apply offsets
        place_x = center_x + horizontal_offset - (LayoutHelper.PLACE_WIDTH / 2)
        place_y = center_y + vertical_offset - (LayoutHelper.PLACE_HEIGHT / 2)
        
        return (place_x, place_y)
    
    # ============================================================================
    # TRANSITION POSITIONING
    # ============================================================================
    
    @staticmethod
    def calculate_transition_position_at_element(
        element_x: float,
        element_y: float,
        element_width: float,
        element_height: float
    ) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        """
        Calculate transition position AT BPMN element location
        
        Transition inherits position and dimension from BPMN element
        This is the most common case for Tasks
        
        Returns:
            ((x, y), (width, height))
        """
        position = (element_x, element_y)
        dimension = (element_width, element_height)
        
        return position, dimension
    
    @staticmethod
    def calculate_transition_position_center(
        element_x: float,
        element_y: float,
        element_width: float,
        element_height: float
    ) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        """
        Calculate transition position at CENTER of element
        
        With default transition dimensions
        Useful for Events and Gateways (smaller elements)
        
        Returns:
            ((x, y), (width, height))
        """
        trans_x = element_x + (element_width / 2) - (LayoutHelper.TRANSITION_WIDTH / 2)
        trans_y = element_y + (element_height / 2) - (LayoutHelper.TRANSITION_HEIGHT / 2)
        
        position = (trans_x, trans_y)
        dimension = (LayoutHelper.TRANSITION_WIDTH, LayoutHelper.TRANSITION_HEIGHT)
        
        return position, dimension
    
    @staticmethod
    def calculate_transition_position_between_places(
        place1_x: float,
        place1_y: float,
        place2_x: float,
        place2_y: float
    ) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        """
        Calculate transition position BETWEEN two places
        
        Transition positioned at midpoint
        Useful for silent transitions in gateway patterns
        
        Returns:
            ((x, y), (width, height))
        """
        trans_x = (place1_x + place2_x) / 2
        trans_y = (place1_y + place2_y) / 2
        
        position = (trans_x, trans_y)
        dimension = (LayoutHelper.TRANSITION_WIDTH, LayoutHelper.TRANSITION_HEIGHT)
        
        return position, dimension
    
    # ============================================================================
    # GATEWAY-SPECIFIC POSITIONING
    # ============================================================================
    
    @staticmethod
    def calculate_gateway_split_positions(
        gateway_x: float,
        gateway_y: float,
        gateway_width: float,
        gateway_height: float,
        num_branches: int
    ) -> List[Tuple[float, float]]:
        """
        Calculate positions for places after gateway split (diverging)
        
        Distributes places vertically around gateway
        
        Args:
            gateway_x, gateway_y: Gateway position
            gateway_width, gateway_height: Gateway dimensions
            num_branches: Number of outgoing branches
        
        Returns:
            List of (x, y) positions for each branch place
        """
        positions = []
        
        # Center Y position of gateway
        gateway_center_y = gateway_y + (gateway_height / 2)
        
        # Calculate total height needed for all branches
        total_height = (num_branches - 1) * LayoutHelper.GATEWAY_SPLIT_VERTICAL_SPACING
        
        # Starting Y position (centered around gateway)
        start_y = gateway_center_y - (total_height / 2)
        
        # X position (right of gateway)
        place_x = gateway_x + gateway_width + LayoutHelper.PLACE_OFFSET_RIGHT
        
        for i in range(num_branches):
            place_y = start_y + (i * LayoutHelper.GATEWAY_SPLIT_VERTICAL_SPACING) - (LayoutHelper.PLACE_HEIGHT / 2)
            positions.append((place_x, place_y))
        
        logger.debug(f"   Gateway split: {num_branches} branches distributed vertically")
        
        return positions
    
    @staticmethod
    def calculate_gateway_join_positions(
        gateway_x: float,
        gateway_y: float,
        gateway_width: float,
        gateway_height: float,
        num_branches: int
    ) -> List[Tuple[float, float]]:
        """
        Calculate positions for places before gateway join (converging)
        
        Distributes places vertically before gateway
        
        Args:
            gateway_x, gateway_y: Gateway position
            gateway_width, gateway_height: Gateway dimensions
            num_branches: Number of incoming branches
        
        Returns:
            List of (x, y) positions for each branch place
        """
        positions = []
        
        # Center Y position of gateway
        gateway_center_y = gateway_y + (gateway_height / 2)
        
        # Calculate total height needed for all branches
        total_height = (num_branches - 1) * LayoutHelper.GATEWAY_JOIN_VERTICAL_SPACING
        
        # Starting Y position (centered around gateway)
        start_y = gateway_center_y - (total_height / 2)
        
        # X position (left of gateway)
        place_x = gateway_x - LayoutHelper.PLACE_OFFSET_LEFT
        
        for i in range(num_branches):
            place_y = start_y + (i * LayoutHelper.GATEWAY_JOIN_VERTICAL_SPACING) - (LayoutHelper.PLACE_HEIGHT / 2)
            positions.append((place_x, place_y))
        
        logger.debug(f"   Gateway join: {num_branches} branches distributed vertically")
        
        return positions
    
    # ============================================================================
    # SET LAYOUT TO PETRI NET ELEMENTS
    # ============================================================================
    
    @staticmethod
    def set_place_layout(place, position: Tuple[float, float], 
                        dimension: Optional[Tuple[float, float]] = None):
        """
        Set layout info untuk Place
        
        Args:
            place: Place object
            position: (x, y) position
            dimension: (width, height) dimension (optional, uses default if None)
        """
        place.position = position
        place.dimension = dimension or (LayoutHelper.PLACE_WIDTH, LayoutHelper.PLACE_HEIGHT)
        
        logger.debug(f"      Place {place.id[:30]:30s} positioned at ({position[0]:6.1f}, {position[1]:6.1f})")
    
    @staticmethod
    def set_transition_layout(
        transition,
        position: Tuple[float, float],
        dimension: Optional[Tuple[float, float]] = None
    ):
        """
        Set layout info untuk Transition
        
        Args:
            transition: Transition object
            position: (x, y) position
            dimension: (width, height) dimension (optional, uses default if None)
        """
        transition.position = position
        transition.dimension = dimension or (LayoutHelper.TRANSITION_WIDTH, LayoutHelper.TRANSITION_HEIGHT)
        
        silent_marker = "[τ]" if not transition.label else ""
        logger.debug(f"      Trans {transition.id[:30]:30s} {silent_marker} "
                    f"positioned at ({position[0]:6.1f}, {position[1]:6.1f})")
    
    # ============================================================================
    # FALLBACK POSITIONING (NO BPMN LAYOUT)
    # ============================================================================
    
    @staticmethod
    def calculate_fallback_positions(
        petri_net,
        horizontal_spacing: Optional[float] = None,
        vertical_spacing: Optional[float] = None
    ):
        """
        Calculate fallback positions when BPMN layout is not available
        
        Uses simple grid layout:
        - Places in one column
        - Transitions in another column
        
        Args:
            petri_net: PetriNet object
            horizontal_spacing: Horizontal spacing between columns
            vertical_spacing: Vertical spacing between rows
        """
        h_spacing = horizontal_spacing or LayoutHelper.FALLBACK_HORIZONTAL_SPACING
        v_spacing = vertical_spacing or LayoutHelper.FALLBACK_VERTICAL_SPACING
        
        current_y = LayoutHelper.FALLBACK_START_Y
        
        # Layout places (column 1)
        place_x = LayoutHelper.FALLBACK_START_X
        for place_id, place in petri_net.places.items():
            if place.position == (0, 0):  # Only set if not already set
                LayoutHelper.set_place_layout(place, (place_x, current_y))
                current_y += v_spacing
        
        # Layout transitions (column 2)
        current_y = LayoutHelper.FALLBACK_START_Y
        transition_x = LayoutHelper.FALLBACK_START_X + h_spacing
        
        for trans_id, transition in petri_net.transitions.items():
            if transition.position == (0, 0):  # Only set if not already set
                LayoutHelper.set_transition_layout(transition, (transition_x, current_y))
                current_y += v_spacing
        
        logger.info("⚠️  Used fallback positioning (no BPMN layout available)")
    
    # ============================================================================
    # UTILITY FUNCTIONS
    # ============================================================================
    
    @staticmethod
    def distance_between_points(
        x1: float, y1: float,
        x2: float, y2: float
    ) -> float:
        """Calculate Euclidean distance between two points"""
        return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    
    @staticmethod
    def is_horizontal_flow(
        element1_x: float,
        element1_y: float,
        element2_x: float,
        element2_y: float,
        threshold: float = 50.0
    ) -> bool:
        """
        Check if flow between two elements is primarily horizontal
        
        Args:
            element1_x, element1_y: Position of first element
            element2_x, element2_y: Position of second element
            threshold: Y-difference threshold to consider flow as horizontal
        
        Returns:
            True if flow is horizontal, False if vertical or diagonal
        """
        y_diff = abs(element2_y - element1_y)
        return y_diff < threshold
    
    @staticmethod
    def log_layout_summary(petri_net):
        """
        Log summary of layout information
        
        Useful for debugging layout issues
        """
        places_with_layout = sum(1 for p in petri_net.places.values() if p.position != (0, 0))
        trans_with_layout = sum(1 for t in petri_net.transitions.values() if t.position != (0, 0))
        
        total_places = len(petri_net.places)
        total_trans = len(petri_net.transitions)
        
        logger.info(f"📊 Layout Summary:")
        logger.info(f"   Places with position:     {places_with_layout}/{total_places}")
        logger.info(f"   Transitions with position: {trans_with_layout}/{total_trans}")
        
        if places_with_layout == 0 and trans_with_layout == 0:
            logger.warning("   ⚠️  No elements have positioning - fallback will be used")