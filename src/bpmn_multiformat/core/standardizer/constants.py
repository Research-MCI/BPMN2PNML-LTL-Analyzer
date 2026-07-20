# Default constants for JSON Standardization Engine
from enum import Enum

DEFAULT_VERSION = "1.0.0"

class FormatType(str, Enum):
    XML = "xml"
    XPDL = "xpdl"
    BPMN = "bpmn"

SUPPORTED_FORMATS = [f.value for f in FormatType]

DEFAULT_PROCESS_TYPE = "private"
DEFAULT_IS_EXECUTABLE = False
