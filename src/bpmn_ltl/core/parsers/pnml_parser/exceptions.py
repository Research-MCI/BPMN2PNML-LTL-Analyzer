"""
PNML Parser Exceptions

Custom exceptions for PNML parsing errors
"""


class PNMLParseError(Exception):
    """Base exception for PNML parsing errors"""
    def __init__(self, message: str, line_number: int = None, details: dict = None):
        self.message = message
        self.line_number = line_number
        self.details = details or {}
        super().__init__(self.format_message())
    
    def format_message(self) -> str:
        """Format error message with context"""
        msg = f"PNML Parse Error: {self.message}"
        if self.line_number:
            msg += f" (line {self.line_number})"
        if self.details:
            msg += f"\nDetails: {self.details}"
        return msg


class PNMLStructureError(PNMLParseError):
    """Exception for invalid PNML structure"""
    pass


class PNMLValidationError(PNMLParseError):
    """Exception for PNML validation errors"""
    pass


class PNMLElementError(PNMLParseError):
    """Exception for invalid PNML elements"""
    pass


class PNMLFileError(PNMLParseError):
    """Exception for file reading errors"""
    pass