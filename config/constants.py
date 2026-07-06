"""
config/constants.py
-------------------
Application-wide constants.

Rule: if a value is used in more than one place, it belongs here.
Never hardcode strings like technique names or rating ranges in business logic.
"""

from enum import Enum


# ── Lucid Dreaming Techniques ─────────────────────────────────────────────────
class Technique(str, Enum):
    """Recognised induction techniques.
    Using an Enum ensures only valid names are stored in the DB and
    lets IDE autocomplete catch typos at development time.
    """
    MILD = "MILD"        # Mnemonic Induction of Lucid Dreams
    WILD = "WILD"        # Wake-Initiated Lucid Dreams
    FILD = "FILD"        # Finger-Induced Lucid Dreams
    SSILD = "SSILD"      # Senses Initiated Lucid Dreams
    WBTB = "WBTB"        # Wake Back To Bed (often combined with others)
    DILD = "DILD"        # Dream-Initiated Lucid Dreams (natural / spontaneous)
    DEILD = "DEILD"      # Dream Exit-Induced Lucid Dreams
    NONE = "NONE"        # No technique used


# ── Reality Check Methods ─────────────────────────────────────────────────────
class RealityCheckMethod(str, Enum):
    HAND = "hand"        # Count fingers / look at hands
    NOSE = "nose"        # Pinch nose and try to breathe
    TEXT = "text"        # Read text twice to check consistency
    MIRROR = "mirror"    # Look at reflection
    CLOCK = "clock"      # Check time twice
    CUSTOM = "custom"    # User-defined method


# ── Rating Scales ─────────────────────────────────────────────────────────────
RATING_MIN: int = 1
RATING_MAX: int = 5
RATING_CHOICES: list[int] = list(range(RATING_MIN, RATING_MAX + 1))


# ── Caffeine Levels ───────────────────────────────────────────────────────────
class CaffeineLevel(str, Enum):
    NONE = "none"
    LOW = "low"      # 1 cup of coffee / tea
    MEDIUM = "medium"
    HIGH = "high"    # 3+ cups


# ── Emotional Tone ────────────────────────────────────────────────────────────
class EmotionalTone(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    ANXIOUS = "anxious"
    FEARFUL = "fearful"
    EXCITING = "exciting"
    SAD = "sad"
    MIXED = "mixed"


# ── Import Methods ────────────────────────────────────────────────────────────
class ImportMethod(str, Enum):
    WIZARD = "wizard"   # Step-by-step onboarding wizard
    CSV = "csv"         # CSV file upload


# ── Import Status ─────────────────────────────────────────────────────────────
class ImportStatus(str, Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


# ── Gemini Model Routing ─────────────────────────────────────────────────────
# Maps task categories to the appropriate Gemini model tier.
# Actual model names come from settings.py — these are logical task labels.
class GeminiTask(str, Enum):
    """Logical task categories that determine which Gemini model chain is used.

    COMPLEX chain (dream_analysis, weekly_report):
        1st → gemini-2.5-flash-preview-05-20   (most capable)
        2nd → gemini-2.0-flash                  (fallback if primary quota hit)
        3rd → gemini-2.5-flash                  (last resort)

    LITE chain (simple_qa):
        1st → gemini-2.5-flash-lite-preview-06-17  (fastest, best free-tier quota)
        2nd → gemini-2.0-flash-lite                 (fallback)

    EMBEDDING:
        → gemini-embedding-001 (never falls back)
    """
    SIMPLE_QA      = "simple_qa"       # Quick answers, one-line summaries → LITE chain
    DREAM_ANALYSIS = "dream_analysis"  # Full per-dream coaching card       → COMPLEX chain
    WEEKLY_REPORT  = "weekly_report"   # Weekly pattern summary             → COMPLEX chain
    EMBEDDING      = "embedding"       # Journal text → vector (dedicated model)


# ── ML / Analysis ─────────────────────────────────────────────────────────────
PLATEAU_THRESHOLD_DAYS: int = 14     # Days without a lucid dream → trigger plateau alert
MAX_BACKFILL_DAYS: int = 90          # Max days a user can import via the wizard/CSV
EMBEDDING_DIMENSION: int = 3072      # gemini-embedding-001 full output dimension

# ── Coaching Card ─────────────────────────────────────────────────────────────
COACHING_CARD_CACHE_HOURS: int = 24  # Re-generate at most once per day per user

# ── CSV Import Template ───────────────────────────────────────────────────────
CSV_REQUIRED_COLUMNS: list[str] = [
    "date",
    "sleep_hours",
    "technique",
    "was_lucid",
    "recall_quality",
]
CSV_OPTIONAL_COLUMNS: list[str] = [
    "bedtime",
    "wake_time",
    "sleep_quality",
    "wbtb_used",
    "stress_level",
    "notes",
]
