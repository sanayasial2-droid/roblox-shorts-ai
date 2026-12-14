"""Pydantic schemas for agent contracts and REST API responses."""

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class VisualBeat(BaseModel):
    """Single timed beat inside a Short's editing plan."""

    beat_index: int
    start_sec: float
    end_sec: float
    narration: str
    on_screen_hook: str = ""
    scene_category: Literal["obby", "chase", "reaction", "fail", "victory", "showcase", "meme_overlay"] = "obby"
    camera_motion: Literal["punch_in", "zoom_out", "ken_burns", "shake", "whip_pan", "static_pop"] = "punch_in"
    transition_in: Literal["cut", "flash", "zoom_blur", "wipe_up"] = "cut"
    sfx_cue: Literal["none", "whoosh", "pop", "boom", "chime", "riser", "glitch"] = "pop"
    hud_badge: str = ""
    chat_bubble: str = ""


class ProductionPlan(BaseModel):
    """Complete scene-by-scene production & editing plan created by Agent B."""

    title_seed: str
    roblox_game: str
    universe_id: Optional[str] = None
    format_archetype: str
    hook_text: str
    full_script: str
    loop_ending: str
    music_mood: Literal["hype_arcade", "mystery_synth", "chaos_meme", "victory_chill"] = "hype_arcade"
    voice_name: str = "en-US-AndrewNeural"
    target_duration_sec: float = Field(default=36.0, ge=30.0, le=60.0)
    beats: list[VisualBeat]
    hashtags: list[str] = Field(default_factory=list)
    contains_synthetic_media: bool = True


class WordTiming(BaseModel):
    """Word-level timestamp for dynamic karaoke captions."""

    word: str
    start_sec: float
    end_sec: float


class QCReport(BaseModel):
    """Structured inspection result from Agent E."""

    passed: bool
    resolution: str
    aspect_ratio_ok: bool
    duration_sec: float
    duration_ok: bool
    audio_present: bool
    mean_volume_db: float
    max_volume_db: float
    audio_ok: bool
    black_frames_detected: int
    black_frames_ok: bool
    caption_coverage_pct: float
    caption_spelling_ok: bool
    caption_timing_ok: bool
    licensing_ok: bool
    anti_repetition_ok: bool
    issues: list[str] = Field(default_factory=list)
    repair_directives: list[str] = Field(default_factory=list)


class DashboardOverviewOut(BaseModel):
    videos_produced_today: int
    videos_published_total: int
    scheduled_videos: int
    failed_jobs: int
    total_views: int
    subscriber_growth: int
    automation_enabled: bool
    zero_budget_enforced: bool
    quota_summary: list[dict[str, Any]]


class SettingsUpdateIn(BaseModel):
    automation_enabled: Optional[bool] = None
    daily_upload_limit: Optional[int] = Field(default=None, ge=1, le=2)
    publishing_frequency: Optional[str] = None
    primary_timezone: Optional[str] = None
    min_hours_apart: Optional[int] = Field(default=None, ge=2, le=12)
    storage_provider: Optional[Literal["local", "cloudinary", "gdrive"]] = None


class TriggerRunIn(BaseModel):
    target_count: int = Field(default=2, ge=1, le=2)
    dry_run: bool = False


class StudioSwipeMetricsIn(BaseModel):
    """Optional manual import for YouTube Studio 'Viewed vs. Swiped Away' metric."""

    video_id: int
    viewed_vs_swiped_pct: float = Field(ge=0.0, le=100.0)
    us_audience_share_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
