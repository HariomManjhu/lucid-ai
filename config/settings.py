"""
config/settings.py
------------------
Central application settings loaded from environment variables via Pydantic Settings.

Why Pydantic Settings?
- Type-safe: each variable has an explicit type and default.
- Validated on startup: the app crashes immediately with a clear error
  if a required variable is missing, not silently at runtime.
- Single source of truth: every module imports `settings` from here,
  no scattered os.getenv() calls.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # silently ignore unknown env vars
    )

    # ── App ───────────────────────────────────────────────────────────────────
    app_name: str = Field(default="Lucid AI")
    app_env: str = Field(default="development")
    secret_key: str = Field(..., description="Main app secret, used for session signing")
    debug: bool = Field(default=False)

    # ── Database ──────────────────────────────────────────────────────────────
    database_url: str = Field(
        ...,
        description="Full PostgreSQL connection string. "
                    "Example: postgresql://user:pass@host:5432/dbname",
    )

    # ── Google Gemini ─────────────────────────────────────────────────────────
    # Single API key covers all Gemini models (Flash, Pro, Embedding).
    gemini_api_key: str = Field(..., description="Google Gemini API key from AI Studio")

    # ── Model tiers (priority order for text generation) ──────────────────────
    #
    # COMPLEX tasks (dream analysis, coaching card, weekly report):
    #   1st → gemini-2.5-flash-preview-05-20  (most capable)
    #   2nd → gemini-2.0-flash                (solid fallback)
    #   3rd → gemini-2.5-flash                (if 2.0 also at limit)
    #
    # SIMPLE tasks (one-liners, quick summaries, pattern labels):
    #   1st → gemini-2.5-flash-lite-preview-06-17  (fastest / free-tier friendly)
    #   2nd → gemini-2.0-flash-lite                 (fallback lite)
    #
    # Embedding (always a single dedicated model):
    #   → gemini-embedding-001
    #
    # To override any model, set the matching env var in .env.
    # The fallback chain in gemini_client.py will try each tier in order,
    # catching RESOURCE_EXHAUSTED (429) and NOT_FOUND (404) before moving on.

    # Complex tier (ordered: best → safe fallback)
    gemini_complex_primary: str = Field(
        default="gemini-3.5-flash",
        description="Most capable Flash model for complex tasks (coaching, analysis)",
    )
    gemini_complex_secondary: str = Field(
        default="gemini-3-flash",
        description="Fallback for complex tasks if primary is rate-limited",
    )
    gemini_complex_tertiary: str = Field(
        default="gemini-3.1-flash-lite",
        description="Third-tier fallback for complex tasks",
    )

    # Lite tier (ordered: fastest → reliable fallback)
    gemini_lite_primary: str = Field(
        default="gemini-3.1-flash-lite",
        description="Fastest model for simple tasks (summaries, labels)",
    )
    gemini_lite_secondary: str = Field(
        default="gemini-3-flash",
        description="Fallback lite model if primary lite is rate-limited",
    )

    # Embedding (fixed model — do not change unless Google releases a new one)
    gemini_embedding_model: str = Field(
        default="gemini-embedding-001",
        description="Embedding model for semantic dream journal search",
    )

    # ── Legacy aliases (kept for backward compat with any code still using them)
    @property
    def gemini_flash_model(self) -> str:
        return self.gemini_lite_primary

    @property
    def gemini_pro_model(self) -> str:
        return self.gemini_complex_primary

    # ── JWT ───────────────────────────────────────────────────────────────────
    jwt_secret_key: str = Field(..., description="Secret for JWT signing")
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_token_expire_minutes: int = Field(default=10080)  # 7 days

    # ── ML ────────────────────────────────────────────────────────────────────
    ml_min_entries_for_training: int = Field(
        default=14,
        description="Minimum number of sleep entries (incl. imports) before ML activates",
    )
    ml_training_window_days: int = Field(
        default=90,
        description="Rolling window (days) used for ML feature engineering",
    )

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


# Module-level singleton — import this everywhere
settings = Settings()
