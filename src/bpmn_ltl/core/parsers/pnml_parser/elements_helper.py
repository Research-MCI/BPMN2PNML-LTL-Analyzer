"""
PNML Elements Helper

Utility functions for extracting data from PNML XML elements using XPath
"""

from typing import Optional, List
from lxml import etree


def extract_text(element: etree._Element, xpath: str, default: Optional[str] = None) -> Optional[str]:
    """
    Extract text content from nested XML element using XPath
    
    Args:
        element: Parent XML element
        xpath: XPath expression
        default: Default value if not found
    
    Returns:
        Extracted text or default value
    
    Example:
        >>> extract_text(place_elem, "./name/text/text()", default="Unnamed")
        "Start Place"
    """
    try:
        results = element.xpath(xpath)
        if results and len(results) > 0:
            text = str(results[0]).strip()
            return text if text else default
        return default
    except Exception:
        return default


def extract_int(element: etree._Element, xpath: str, default: int = 0) -> int:
    """
    Extract integer value from nested XML element using XPath
    
    Args:
        element: Parent XML element
        xpath: XPath expression
        default: Default value if not found or invalid
    
    Returns:
        Extracted integer or default value
    
    Example:
        >>> extract_int(place_elem, "./initialMarking/text/text()", default=0)
        1
    """
    try:
        text = extract_text(element, xpath)
        if text is None:
            return default
        return int(text)
    except (ValueError, TypeError):
        return default


def extract_attribute(element: etree._Element, attr_name: str, default: Optional[str] = None) -> Optional[str]:
    """
    Extract attribute value from XML element
    
    Args:
        element: XML element
        attr_name: Attribute name
        default: Default value if not found
    
    Returns:
        Attribute value or default
    
    Example:
        >>> extract_attribute(place_elem, "id")
        "place_01"
    """
    value = element.get(attr_name)
    return value if value is not None else default


def has_child_element(element: etree._Element, xpath: str) -> bool:
    """
    Check if element has a child matching XPath
    
    Args:
        element: Parent XML element
        xpath: XPath expression
    
    Returns:
        True if child exists, False otherwise
    
    Example:
        >>> has_child_element(trans_elem, "./name")
        True
    """
    try:
        results = element.xpath(xpath)
        return len(results) > 0
    except Exception:
        return False


def get_all_elements(root: etree._Element, xpath: str) -> List[etree._Element]:
    """
    Get all elements matching XPath
    
    Args:
        root: Root XML element
        xpath: XPath expression
    
    Returns:
        List of matching elements
    
    Example:
        >>> get_all_elements(net_elem, ".//place")
        [<Element place>, <Element place>, ...]
    """
    try:
        return root.xpath(xpath)
    except Exception:
        return []


def validate_required_attribute(element: etree._Element, attr_name: str, element_type: str) -> str:
    """
    Validate and extract required attribute
    
    Args:
        element: XML element
        attr_name: Attribute name
        element_type: Element type (for error message)
    
    Returns:
        Attribute value
    
    Raises:
        ValueError: If attribute is missing
    
    Example:
        >>> validate_required_attribute(place_elem, "id", "place")
        "place_01"
    """
    value = element.get(attr_name)
    if value is None or value.strip() == "":
        raise ValueError(f"{element_type} element missing required attribute '{attr_name}'")
    return value.strip()


def safe_element_line(element: etree._Element) -> Optional[int]:
    """
    Get line number of element in source XML (for error reporting)
    
    Args:
        element: XML element
    
    Returns:
        Line number or None
    """
    try:
        return element.sourceline
    except Exception:
        return None