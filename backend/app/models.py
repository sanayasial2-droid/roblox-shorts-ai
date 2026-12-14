"""SQLAlchemy ORM models for concepts, scripts, videos, footage, jobs, analytics, and quotas."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TrendResearch(Base):
    __tablename__ = "trend_researches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_date: Mapped[str] = mapped_column(String(20), index=True)
    niche: Mapped[str] = mapped_column(String(64), default="roblox_shorts")
    trending_games: Mapped[list] = mapped_column(JSON, default=list)
    meme_formats: Mapped[list] = mapped_column(JSON, default=list)
    hook_patterns: Mapped[list] = mapped_column(JSON, default=list)
    opportunities: Mapped[list] = mapped_column(JSON, default=list)
    raw_summary: Mapped[str] = mapped_column(Text, default="")
    provider_used: Mapped[str] = mapped_column(String(64), default="heuristic")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VideoConcept(Base):
    __tablename__ = "video_concepts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    research_id: Mapped[Optional[int]] = mapped_column(ForeignKey("trend_researches.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(160))
    roblox_game: Mapped[str] = mapped_column(String(120), index=True)
    universe_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    format_archetype: Mapped[str] = mapped_column(String(64))
    hook_text: Mapped[str] = mapped_column(String(240))
    premise: Mapped[str] = mapped_column(Text)
    loop_ending: Mapped[str] = mapped_column(Text)
    originality_score: Mapped[float] = mapped_column(Float, default=0.0)
    entertainment_score: Mapped[float] = mapped_column(Float, default=0.0)
    total_score: Mapped[float] = mapped_column(Float, default=0.0)
    similarity_hash: Mapped[str] = mapped_column(String(64), index=True)
    selected: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="proposed")  # proposed, selected, rejected, produced
    rejection_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    videos: Mapped[list["ShortVideo"]] = relationship(back_populates="concept")


class FootageAsset(Base):
    __tablename__ = "footage_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asset_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    roblox_game: Mapped[str] = mapped_column(String(120), index=True)
    scene_category: Mapped[str] = mapped_column(String(64), index=True)  # obby, chase, reaction, fail, victory, showcase
    energy_level: Mapped[str] = mapped_column(String(24), default="high")  # low, medium, high
    license_type: Mapped[str] = mapped_column(String(48), default="original_creator")
    source_note: Mapped[str] = mapped_column(String(255), default="")
    permitted: Mapped[bool] = mapped_column(Boolean, default=True)
    local_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    remote_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    duration_sec: Mapped[float] = mapped_column(Float, default=0.0)
    width: Mapped[int] = mapped_column(Integer, default=1080)
    height: Mapped[int] = mapped_column(Integer, default=1920)
    times_used: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ShortVideo(Base):
    __tablename__ = "short_videos"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_video_idempotency"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    concept_id: Mapped[Optional[int]] = mapped_column(ForeignKey("video_concepts.id"), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), index=True)

    # Creative & Script
    script_text: Mapped[str] = mapped_column(Text)
    production_plan: Mapped[dict] = mapped_column(JSON, default=dict)
    caption_segments: Mapped[list] = mapped_column(JSON, default=list)

    # Rendered Media & Assets
    video_local_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    video_remote_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    thumbnail_local_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    thumbnail_remote_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    duration_sec: Mapped[float] = mapped_column(Float, default=0.0)
    resolution: Mapped[str] = mapped_column(String(32), default="1080x1920")
    contains_synthetic_media: Mapped[bool] = mapped_column(Boolean, default=True)

    # Quality Control (Agent E)
    qc_status: Mapped[str] = mapped_column(String(32), default="pending")  # pending, passed, repaired, rejected
    qc_report: Mapped[dict] = mapped_column(JSON, default=dict)
    repair_attempts: Mapped[int] = mapped_column(Integer, default=0)

    # Publishing & Scheduling (Agent F)
    publish_status: Mapped[str] = mapped_column(
        String(32), default="draft", index=True
    )  # draft, qc_passed, scheduled, published, failed, rejected
    youtube_title: Mapped[str] = mapped_column(String(120), default="")
    youtube_description: Mapped[str] = mapped_column(Text, default="")
    youtube_hashtags: Mapped[list] = mapped_column(JSON, default=list)
    youtube_video_id: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    youtube_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    scheduled_publish_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    target_us_timezone: Mapped[str] = mapped_column(String(64), default="America/New_York")
    scheduled_local_label: Mapped[str] = mapped_column(String(64), default="")
    published_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    upload_attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    concept: Mapped[Optional[VideoConcept]] = relationship(back_populates="videos")
    analytics: Mapped[list["AnalyticsSnapshot"]] = relationship(back_populates="video")


class JobRun(Base):
    __tablename__ = "job_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_uuid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    job_type: Mapped[str] = mapped_column(String(48), default="daily_production")
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)  # queued, running, completed, partial, failed
    current_stage: Mapped[str] = mapped_column(String(64), default="init")
    current_agent: Mapped[str] = mapped_column(String(64), default="Orchestrator")
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    target_count: Mapped[int] = mapped_column(Integer, default=2)
    produced_count: Mapped[int] = mapped_column(Integer, default=0)
    scheduled_count: Mapped[int] = mapped_column(Integer, default=0)
    checkpoint_data: Mapped[dict] = mapped_column(JSON, default=dict)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AgentLog(Base):
    __tablename__ = "agent_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_run_id: Mapped[Optional[int]] = mapped_column(ForeignKey("job_runs.id"), nullable=True, index=True)
    agent_name: Mapped[str] = mapped_column(String(64), index=True)
    level: Mapped[str] = mapped_column(String(16), default="INFO")  # INFO, WARNING, ERROR
    task_name: Mapped[str] = mapped_column(String(128))
    message: Mapped[str] = mapped_column(Text)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ScheduleWindow(Base):
    __tablename__ = "schedule_windows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slot_name: Mapped[str] = mapped_column(String(64), unique=True)  # e.g., us_afternoon_et, us_evening_et_pt
    timezone_name: Mapped[str] = mapped_column(String(64), default="America/New_York")
    local_hour: Mapped[int] = mapped_column(Integer)
    local_minute: Mapped[int] = mapped_column(Integer, default=0)
    priority_weight: Mapped[float] = mapped_column(Float, default=1.0)
    sample_count: Mapped[int] = mapped_column(Integer, default=0)
    avg_views: Mapped[float] = mapped_column(Float, default=0.0)
    avg_retention_pct: Mapped[float] = mapped_column(Float, default=0.0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    rationale: Mapped[str] = mapped_column(String(255), default="")


class AnalyticsSnapshot(Base):
    __tablename__ = "analytics_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    video_id: Mapped[int] = mapped_column(ForeignKey("short_videos.id"), index=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    views: Mapped[int] = mapped_column(Integer, default=0)
    engaged_views: Mapped[int] = mapped_column(Integer, default=0)
    likes: Mapped[int] = mapped_column(Integer, default=0)
    comments: Mapped[int] = mapped_column(Integer, default=0)
    subscribers_gained: Mapped[int] = mapped_column(Integer, default=0)
    avg_view_duration_sec: Mapped[float] = mapped_column(Float, default=0.0)
    avg_view_percentage: Mapped[float] = mapped_column(Float, default=0.0)
    viewed_vs_swiped_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # Studio manual/future import
    us_audience_share_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    publish_hour_et: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="youtube_api")

    video: Mapped[ShortVideo] = relationship(back_populates="analytics")


class QuotaUsage(Base):
    __tablename__ = "quota_usage"
    __table_args__ = (UniqueConstraint("usage_date", "service_name", name="uq_quota_date_service"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    usage_date: Mapped[str] = mapped_column(String(16), index=True)  # YYYY-MM-DD (PT)
    service_name: Mapped[str] = mapped_column(String(64), index=True)  # gemini, groq, youtube_data, youtube_uploads, cloudinary
    units_used: Mapped[int] = mapped_column(Integer, default=0)
    units_limit: Mapped[int] = mapped_column(Integer, default=0)
    requests_count: Mapped[int] = mapped_column(Integer, default=0)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SystemSettings(Base):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    automation_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    daily_upload_limit: Mapped[int] = mapped_column(Integer, default=2)
    publishing_frequency: Mapped[str] = mapped_column(String(32), default="2_per_day")
    primary_timezone: Mapped[str] = mapped_column(String(64), default="America/New_York")
    min_hours_apart: Mapped[int] = mapped_column(Integer, default=4)
    zero_budget_locked: Mapped[bool] = mapped_column(Boolean, default=True)
    storage_provider: Mapped[str] = mapped_column(String(32), default="local")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
