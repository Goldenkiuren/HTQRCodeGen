"""HTQRCodeGen: halftone QR codes that show a picture and still scan."""
from .halftone import DataTooLongError, generate

__all__ = ["DataTooLongError", "generate"]
__version__ = "2.0.0"
