"""
Naming Helper
Conventions untuk naming Petri Net elements sesuai aturan
"""


class NamingHelper:
    """
    Helper untuk generate names sesuai conventions
    
    Conventions:
    - Start place: start_p_{process_id}
    - End place: end_p_{process_id}
    - Transition dari element: t_{element_id} atau element_id langsung
    - Place dari sequence flow: flow_id
    - Silent transition: no label
    """
    
    @staticmethod
    def get_start_place_id(process_id: str) -> str:
        """Get ID untuk start place"""
        return f"start_p_{process_id}"
    
    @staticmethod
    def get_end_place_id(process_id: str) -> str:
        """Get ID untuk end place"""
        return f"end_p_{process_id}"
    
    @staticmethod
    def get_transition_id(element_id: str, suffix: str = "") -> str:
        """
        Get ID untuk transition
        
        Args:
            element_id: ID dari BPMN element
            suffix: Suffix tambahan (untuk complex rules)
        
        Returns:
            Transition ID
        """
        if suffix:
            return f"{element_id}{suffix}"
        return element_id
    
    @staticmethod
    def get_place_id_from_flow(flow_id: str) -> str:
        """
        Get ID untuk place dari sequence flow
        Convention: Place ID = Flow ID
        """
        return flow_id
    
    @staticmethod
    def get_exclusive_decision_transition_id(gateway_id: str, flow_id: str) -> str:
        """
        Get transition ID untuk exclusive decision (1 transition per outgoing path).
        Format: t_{gateway_id}_split_{flow_id}

        flow_id (unik global) + penanda peran `split` menjamin keunikan. Tanpa ini,
        decision gateway yang terhubung LANGSUNG ke merge gateway (flow gateway→gateway)
        akan bentrok dengan transition merge: keduanya dulu memetakan ke
        `t_{decision}_to_{merge}` yang sama (lihat get_exclusive_merge_transition_id).
        """
        return f"t_{gateway_id}_split_{flow_id}"

    @staticmethod
    def get_exclusive_merge_transition_id(gateway_id: str, flow_id: str) -> str:
        """
        Get transition ID untuk exclusive merge (1 transition per incoming path).
        Format: t_{gateway_id}_merge_{flow_id}

        Penanda peran `merge` + flow_id memisahkannya dari transition decision di
        ujung flow yang sama (kasus gateway decision → gateway merge langsung).
        """
        return f"t_{gateway_id}_merge_{flow_id}"
    
    @staticmethod
    def get_subprocess_internal_place_id(subprocess_id: str) -> str:
        """
        Get ID untuk internal place di sub-process
        Format: Pt_{subprocess_id}
        """
        return f"Pt_{subprocess_id}"
    
    @staticmethod
    def get_subprocess_start_transition_id(subprocess_id: str) -> str:
        """
        Get ID untuk start transition di sub-process
        Format: {subprocess_id}_start
        """
        return f"{subprocess_id}_start"
    
    @staticmethod
    def get_subprocess_complete_transition_id(subprocess_id: str) -> str:
        """
        Get ID untuk complete transition di sub-process
        Format: {subprocess_id}_complete
        """
        return f"{subprocess_id}_complete"