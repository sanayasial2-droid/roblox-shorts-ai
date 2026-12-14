"""FastAPI REST API & Control Plane for the Autonomous Roblox Shorts Dashboard."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.agents.analytics_agent import AnalyticsAgent
from app.agents.orchestrator import PipelineOrchestrator
from app.config import settings
from app.database import SessionLocal, get_db, init_db
from app.models import (
    AgentLog,
    AnalyticsSnapshot,
    FootageAsset,
    JobRun,
    QuotaUsage,
    ScheduleWindow,
    ShortVideo,
    SystemSettings,
    VideoConcept,
)
from app.schemas import SettingsUpdateIn, StudioSwipeMetricsIn, TriggerRunIn
from app.services.scheduler import ensure_default_windows
from app.services.youtube_service import YouTubeService


app = FastAPI(title=settings.app_name, version="1.0.0")

origins = ["*"] if settings.frontend_origin == "*" else [settings.frontend_origin]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    with SessionLocal() as db:
        PipelineOrchestrator(db).ensure_defaults()


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "zero_budget_enforced": settings.enforce_zero_budget and not settings.allow_paid_apis,
        "youtube_connected": YouTubeService.is_configured(),
        "time_utc": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/overview")
def get_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    produced_today = db.query(ShortVideo).filter(ShortVideo.created_at >= today_start).count()
    published_total = db.query(ShortVideo).filter(ShortVideo.publish_status == "published").count()
    scheduled_total = db.query(ShortVideo).filter(ShortVideo.publish_status == "scheduled").count()
    failed_jobs = db.query(JobRun).filter(JobRun.status == "failed").count()

    # Latest views per video
    latest_snaps = (
        db.query(
            AnalyticsSnapshot.video_id,
            func.max(AnalyticsSnapshot.views).label("max_views"),
            func.max(AnalyticsSnapshot.subscribers_gained).label("max_subs"),
        )
        .group_by(AnalyticsSnapshot.video_id)
        .all()
    )
    total_views = sum(r.max_views or 0 for r in latest_snaps)
    sub_growth = sum(r.max_subs or 0 for r in latest_snaps)

    cfg = db.query(SystemSettings).first()
    quotas = db.query(QuotaUsage).order_by(QuotaUsage.id.desc()).limit(10).all()

    return {
        "videos_produced_today": produced_today,
        "videos_published_total": published_total,
        "scheduled_videos": scheduled_total,
        "failed_jobs": failed_jobs,
        "total_views": total_views,
        "subscriber_growth": sub_growth,
        "automation_enabled": cfg.automation_enabled if cfg else True,
        "zero_budget_enforced": settings.enforce_zero_budget and not settings.allow_paid_apis,
        "youtube_connected": YouTubeService.is_configured(),
        "quota_summary": [
            {
                "date": q.usage_date,
                "service": q.service_name,
                "used": q.units_used,
                "limit": q.units_limit,
                "requests": q.requests_count,
            }
            for q in quotas
        ],
    }


@app.get("/api/content")
def get_content_library(db: Session = Depends(get_db)) -> dict[str, Any]:
    concepts = db.query(VideoConcept).order_by(VideoConcept.id.desc()).limit(30).all()
    videos = db.query(ShortVideo).order_by(ShortVideo.id.desc()).limit(30).all()
    footage = db.query(FootageAsset).order_by(FootageAsset.id.desc()).limit(30).all()

    return {
        "concepts": [
            {
                "id": c.id,
                "title": c.title,
                "roblox_game": c.roblox_game,
                "format_archetype": c.format_archetype,
                "hook_text": c.hook_text,
                "originality_score": c.originality_score,
                "entertainment_score": c.entertainment_score,
                "total_score": c.total_score,
                "status": c.status,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in concepts
        ],
        "videos": [
            {
                "id": v.id,
                "concept_id": v.concept_id,
                "youtube_title": v.youtube_title or (v.production_plan or {}).get("title_seed", f"Short #{v.id}"),
                "script_text": v.script_text,
                "duration_sec": v.duration_sec,
                "resolution": v.resolution,
                "qc_status": v.qc_status,
                "qc_report": v.qc_report,
                "publish_status": v.publish_status,
                "scheduled_local_label": v.scheduled_local_label,
                "scheduled_publish_at_utc": v.scheduled_publish_at_utc.isoformat() if v.scheduled_publish_at_utc else None,
                "youtube_video_id": v.youtube_video_id,
                "youtube_url": v.youtube_url,
                "video_url": f"/api/media/video/{v.id}" if v.video_local_path and Path(v.video_local_path).exists() else v.video_remote_url,
                "thumbnail_url": f"/api/media/thumb/{v.id}" if v.thumbnail_local_path and Path(v.thumbnail_local_path).exists() else v.thumbnail_remote_url,
                "last_error": v.last_error,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in videos
        ],
        "footage": [
            {
                "id": f.id,
                "roblox_game": f.roblox_game,
                "scene_category": f.scene_category,
                "license_type": f.license_type,
                "duration_sec": f.duration_sec,
                "times_used": f.times_used,
                "permitted": f.permitted,
            }
            for f in footage
        ],
    }


@app.get("/api/media/video/{video_id}")
def stream_local_video(video_id: int, db: Session = Depends(get_db)):
    v = db.query(ShortVideo).filter(ShortVideo.id == video_id).first()
    if not v or not v.video_local_path or not Path(v.video_local_path).exists():
        raise HTTPException(status_code=404, detail="Local video file not found")
    return FileResponse(v.video_local_path, media_type="video/mp4")


@app.get("/api/media/thumb/{video_id}")
def serve_local_thumb(video_id: int, db: Session = Depends(get_db)):
    v = db.query(ShortVideo).filter(ShortVideo.id == video_id).first()
    if not v or not v.thumbnail_local_path or not Path(v.thumbnail_local_path).exists():
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    return FileResponse(v.thumbnail_local_path, media_type="image/jpeg")


@app.get("/api/analytics")
def get_analytics(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_default_windows(db)
    windows = db.query(ScheduleWindow).order_by(ScheduleWindow.priority_weight.desc()).all()
    snaps = db.query(AnalyticsSnapshot).order_by(AnalyticsSnapshot.id.desc()).limit(60).all()
    insights = AnalyticsAgent(db).summarize_insights()

    return {
        "insights": insights,
        "schedule_windows": [
            {
                "slot_name": w.slot_name,
                "timezone_name": w.timezone_name,
                "local_time": f"{w.local_hour:02d}:{w.local_minute:02d}",
                "priority_weight": w.priority_weight,
                "sample_count": w.sample_count,
                "avg_views": w.avg_views,
                "avg_retention_pct": w.avg_retention_pct,
                "rationale": w.rationale,
            }
            for w in windows
        ],
        "snapshots": [
            {
                "id": s.id,
                "video_id": s.video_id,
                "views": s.views,
                "engaged_views": s.engaged_views,
                "likes": s.likes,
                "comments": s.comments,
                "subscribers_gained": s.subscribers_gained,
                "avg_view_duration_sec": s.avg_view_duration_sec,
                "avg_view_percentage": s.avg_view_percentage,
                "viewed_vs_swiped_pct": s.viewed_vs_swiped_pct,
                "us_audience_share_pct": s.us_audience_share_pct,
                "publish_hour_et": s.publish_hour_et,
                "captured_at": s.captured_at.isoformat() if s.captured_at else None,
            }
            for s in snaps
        ],
    }


@app.post("/api/analytics/studio-swipe")
def import_studio_swipe(payload: StudioSwipeMetricsIn, db: Session = Depends(get_db)) -> dict[str, str]:
    video = db.query(ShortVideo).filter(ShortVideo.id == payload.video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    snap = AnalyticsSnapshot(
        video_id=video.id,
        viewed_vs_swiped_pct=payload.viewed_vs_swiped_pct,
        us_audience_share_pct=payload.us_audience_share_pct,
        source="studio_manual_import",
    )
    db.add(snap)
    db.commit()
    return {"status": "recorded"}


@app.get("/api/agents")
def get_agent_activity(db: Session = Depends(get_db)) -> dict[str, Any]:
    jobs = db.query(JobRun).order_by(JobRun.id.desc()).limit(20).all()
    logs = db.query(AgentLog).order_by(AgentLog.id.desc()).limit(80).all()

    active_job = next((j for j in jobs if j.status == "running"), None)
    return {
        "active_job": (
            {
                "id": active_job.id,
                "run_uuid": active_job.run_uuid,
                "current_agent": active_job.current_agent,
                "current_stage": active_job.current_stage,
                "started_at": active_job.started_at.isoformat() if active_job.started_at else None,
            }
            if active_job
            else None
        ),
        "jobs": [
            {
                "id": j.id,
                "run_uuid": j.run_uuid,
                "job_type": j.job_type,
                "status": j.status,
                "current_agent": j.current_agent,
                "current_stage": j.current_stage,
                "produced_count": j.produced_count,
                "scheduled_count": j.scheduled_count,
                "error_message": j.error_message,
                "started_at": j.started_at.isoformat() if j.started_at else None,
                "finished_at": j.finished_at.isoformat() if j.finished_at else None,
            }
            for j in jobs
        ],
        "logs": [
            {
                "id": l.id,
                "job_run_id": l.job_run_id,
                "agent_name": l.agent_name,
                "level": l.level,
                "task_name": l.task_name,
                "message": l.message,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ],
    }


@app.get("/api/settings")
def get_settings(db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = PipelineOrchestrator(db).ensure_defaults()
    return {
        "automation_enabled": cfg.automation_enabled,
        "daily_upload_limit": cfg.daily_upload_limit,
        "publishing_frequency": cfg.publishing_frequency,
        "primary_timezone": cfg.primary_timezone,
        "min_hours_apart": cfg.min_hours_apart,
        "zero_budget_locked": True,
        "storage_provider": cfg.storage_provider,
        "youtube_connected": YouTubeService.is_configured(),
        "github_dispatch_configured": bool(settings.github_repo and settings.github_pat),
        "gemini_configured": bool(settings.gemini_api_key),
        "groq_configured": bool(settings.groq_api_key),
    }


@app.patch("/api/settings")
def update_settings(payload: SettingsUpdateIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = PipelineOrchestrator(db).ensure_defaults()
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(cfg, field, val)
    db.commit()
    db.refresh(cfg)
    return get_settings(db)


@app.post("/api/runs/trigger")
def trigger_production_run(payload: TriggerRunIn, background_tasks: BackgroundTasks) -> dict[str, Any]:
    """
    In cloud mode with GitHub Actions configured, dispatches the remote Ubuntu runner so the
    low-end local machine never runs heavy rendering. Otherwise executes locally in background.
    """
    if settings.github_repo and settings.github_pat:
        url = f"https://api.github.com/repos/{settings.github_repo}/actions/workflows/daily-production.yml/dispatches"
        headers = {
            "Authorization": f"Bearer {settings.github_pat}",
            "Accept": "application/vnd.github+json",
        }
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                url,
                headers=headers,
                json={"ref": "main", "inputs": {"target_count": str(payload.target_count), "dry_run": str(payload.dry_run).lower()}},
            )
        if resp.status_code not in (200, 201, 204):
            raise HTTPException(status_code=502, detail=f"GitHub Actions dispatch failed: {resp.text}")
        return {"mode": "github_actions_cloud", "status": "dispatched"}

    def _bg_task():
        with SessionLocal() as bg_db:
            PipelineOrchestrator(bg_db).run_daily_cycle(
                target_count=payload.target_count,
                dry_run=payload.dry_run,
                force=True,
            )

    background_tasks.add_task(_bg_task)
    return {"mode": "background_worker", "status": "queued"}


@app.get("/api/auth/youtube/url")
def youtube_oauth_url() -> dict[str, str | None]:
    url = YouTubeService.build_oauth_authorize_url()
    if not url:
        raise HTTPException(
            status_code=400,
            detail="Set YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET in environment variables first.",
        )
    return {"authorize_url": url}


@app.get("/api/auth/youtube/callback")
def youtube_oauth_callback(code: str = Query(...)) -> dict[str, str]:
    try:
        refresh_token = YouTubeService.exchange_code_for_refresh_token(code)
        # Never log or persist raw token in frontend code; display once for secure secret storage
        return {
            "status": "authorized",
            "instruction": "Copy this refresh_token into your GitHub Secrets / Render env as YOUTUBE_REFRESH_TOKEN, then discard this page.",
            "youtube_refresh_token": refresh_token,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
