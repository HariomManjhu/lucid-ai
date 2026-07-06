"""
config/__init__.py
------------------
Makes config a Python package and re-exports the two most-used
objects so callers can do:

    from config import settings, constants
"""

from config.settings import settings
from config import constants

__all__ = ["settings", "constants"]
