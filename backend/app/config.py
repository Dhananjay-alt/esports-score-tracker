"""Application configuration loaded from environment variables.

Uses pydantic-settings so values come from the process environment first and
fall back to a local ``.env`` file. Secrets must never be committed — see
``.env.example`` for the full list of supported keys.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ---
    app_name: str = "Esports Score Tracker API"
    environment: str = "development"

    # --- Database (used from Phase 1 onward) ---
    database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/score_tracker"
    )

    # --- CORS: comma-separated list of allowed origins ---
    cors_origins: str = "http://localhost:5173"

    # --- Storage ---
    # "local" writes screenshots under local_storage_dir; "supabase" uploads to
    # Supabase Storage. Default local so dev works without external creds.
    storage_backend: str = "local"
    local_storage_dir: str = "uploads"
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB
    allowed_image_types: str = "image/png,image/jpeg,image/webp"

    # --- AI extraction (Groq vision) ---
    groq_api_key: str = ""
    groq_model: str = "meta-llama/llama-4-scout-17b-16e-instruct"
    groq_base_url: str = "https://api.groq.com/openai/v1"

    # --- External services ---
    gemini_api_key: str = ""
    supabase_url: str = ""
    supabase_key: str = ""  # service_role secret (server-side storage, admin)
    supabase_anon_key: str = ""  # publishable/anon key (auth apikey, frontend)
    supabase_storage_bucket: str = "screenshots"

    # --- Auth ---
    # When False, auth is bypassed with a dev user (local/testing only).
    auth_enabled: bool = True

    @property
    def allowed_image_types_set(self) -> set[str]:
        return {t.strip() for t in self.allowed_image_types.split(",") if t.strip()}

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
