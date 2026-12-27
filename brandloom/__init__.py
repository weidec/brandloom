"""BrandLoom — a local-first brand identity generator."""

from .engine import ValidationError, generate_brand, normalize_config
from .presets import APP_NAME, VERSION

__all__ = ["APP_NAME", "VERSION", "ValidationError", "generate_brand", "normalize_config"]
__version__ = VERSION
