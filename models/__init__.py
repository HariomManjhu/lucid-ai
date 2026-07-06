"""
models/__init__.py
------------------
Import all models here so that:
1. Alembic's env.py can discover all tables via Base.metadata.
2. Any module that needs multiple models imports from one place.
"""

from models.user import User
from models.sleep_entry import SleepEntry
from models.dream_entry import DreamEntry
from models.dream_embedding import DreamEmbedding
from models.technique_log import TechniqueLog
from models.habit_log import HabitLog
from models.reality_check_log import RealityCheckLog
from models.coaching_card import CoachingCard
from models.coaching_cache import CoachingCache
from models.import_session import ImportSession
from models.user_ml_model import UserMLModel

__all__ = [
    "User",
    "SleepEntry",
    "DreamEntry",
    "DreamEmbedding",
    "TechniqueLog",
    "HabitLog",
    "RealityCheckLog",
    "CoachingCard",
    "CoachingCache",
    "ImportSession",
    "UserMLModel",
]
