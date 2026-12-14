"""Application configuration and strict ₹0 budget / quota settings."""

from pathlib import Path
from typing import Literal
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App & Security
    app_name: str = "Roblox Shorts AI Studio"
    environment: Literal["development", "production", "test"] = "development"
    api_secret_key: str = "change-me-in-production"
    frontend_origin: str = "*"

    # Strict ₹0 Budget Enforcement
    enforce_zero_budget: bool = True
    allow_paid_apis: bool = False  # Hard guard: must remain False

    # Database (Neon Serverless Postgres in prod, SQLite fallback locally)
    database_url: str = "sqlite:///./data/roblox_shorts.db"

    # Paths
    workspace_dir: Path = Path(__file__).resolve().parents[2]
    data_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data")
    footage_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data" / "footage")
    render_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data" / "renders")
    export_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data" / "exports")

    # AI Inference (Free Tier Only)
    gemini_api_key: str = ""
    gemini_models: list[str] = [
        "gemini-3.8-flash",
        "gemini-4-hydrogen",
        "gemini-3.5-flash-lite",
    ]
    gemini_daily_request_cap: int = 400  # Leave safety buffer under 500 RPD

    groq_api_key: str = ""
    groq_models: list[str] = [
        "openai/gpt-oss-120b",
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-20b",
    ]
    groq_daily_request_cap: int = 85  # Leave safety buffer under 100 RPD

    # Storage (Free Tier: cloudinary, gdrive, or local)
    storage_provider: Literal["local", "cloudinary", "gdrive"] = "local"
    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""
    gdrive_folder_id: str = ""

    # YouTube OAuth2 & Quota Guards
    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    youtube_refresh_token: str = ""
    youtube_redirect_uri: str = "http://localhost:8000/api/auth/youtube/callback"
    youtube_daily_quota_cap: int = 9000  # Safety margin under 10,000 units/day
    youtube_daily_upload_cap: int = 2    # Business rule: max 2 Shorts/day

    # GitHub Actions Remote Trigger (Optional for Dashboard -> Cloud trigger)
    github_repo: str = ""  # e.g., "username/roblox-shorts-ai"
    github_pat: str = ""   # Fine-grained PAT with actions:write

    # Production Targets
    daily_target_shorts: int = 2
    min_duration_sec: float = 30.0
    max_duration_sec: float = 60.0
    video_width: int = 1080
    video_height: int = 1920
    video_fps: int = 30
    max_qc_repairs: int = 2
    max_job_retries: int = 3

    # US Audience Publishing Strategy
    default_us_timezone: str = "America/New_York"
    min_hours_between_uploads: int = 4
    automation_enabled: bool = True

    def ensure_directories(self) -> None:
        """Create required working directories if missing."""
        for p in (self.data_dir, self.footage_dir, self.render_dir, self.export_dir):
            p.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
