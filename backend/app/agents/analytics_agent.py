"""AGENT G: Analytics Agent — tracks performance, retention proxies, US share, and adapts publishing windows."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import AnalyticsSnapshot, ScheduleWindow, ShortVideo
from app.services.youtube_service import YouTubeService


ET_TZ = ZoneInfo("America/New_York")


class AnalyticsAgent:
    """Syncs YouTube performance metrics and feeds optimization signals back to Agents A, B, and Scheduler."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.yt = YouTubeService(db)

    def sync_performance(self) -> dict[str, Any]:
        """Pull latest metrics for uploaded Shorts and update US publishing window weights."""
        uploaded = (
            self.db.query(ShortVideo)
            .filter(ShortVideo.youtube_video_id.isnot(None))
            .order_by(ShortVideo.id.desc())
            .limit(40)
            .all()
        )
        video_ids = [v.youtube_video_id for v in uploaded if v.youtube_video_id]
        api_data = self.yt.fetch_channel_and_video_analytics(video_ids) if video_ids else {"configured": False, "videos": {}}

        updated_count = 0
        us_share = api_data.get("us_share_pct")
        for vid_obj in uploaded:
            yt_id = vid_obj.youtube_video_id
            if not yt_id or yt_id not in api_data.get("videos", {}):
                continue
            metrics = api_data["videos"][yt_id]
            pub_dt = vid_obj.scheduled_publish_at_utc or vid_obj.published_at_utc or vid_obj.created_at
            if pub_dt.tzinfo is None:
                pub_dt = pub_dt.replace(tzinfo=timezone.utc)
            pub_hour_et = pub_dt.astimezone(ET_TZ).hour

            snap = AnalyticsSnapshot(
                video_id=vid_obj.id,
                views=metrics.get("views", 0),
                engaged_views=metrics.get("engaged_views", 0),
                likes=metrics.get("likes", 0),
                comments=metrics.get("comments", 0),
                subscribers_gained=metrics.get("subscribers_gained", 0),
                avg_view_duration_sec=metrics.get("avg_view_duration_sec", 0.0),
                avg_view_percentage=metrics.get("avg_view_percentage", 0.0),
                us_audience_share_pct=us_share,
                publish_hour_et=pub_hour_et,
                source="youtube_api",
            )
            self.db.add(snap)
            updated_count += 1

            # Mark scheduled video as published once its publishAt UTC has passed
            if vid_obj.publish_status == "scheduled" and pub_dt <= datetime.now(timezone.utc):
                vid_obj.publish_status = "published"
                vid_obj.published_at_utc = pub_dt

        self.db.commit()
        self._rebalance_schedule_windows()
        insights = self.summarize_insights()
        insights["synced_snapshots"] = updated_count
        insights["youtube_configured"] = bool(api_data.get("configured"))
        insights["channel"] = api_data.get("channel", {})
        return insights

    def _rebalance_schedule_windows(self) -> None:
        """Adaptively update ScheduleWindow weights using accumulated retention & view performance."""
        windows = self.db.query(ScheduleWindow).all()
        snapshots = self.db.query(AnalyticsSnapshot).all()
        if not windows or not snapshots:
            return

        for win in windows:
            matching = [
                s for s in snapshots
                if s.publish_hour_et is not None and abs(s.publish_hour_et - win.local_hour) <= 1
            ]
            if not matching:
                continue
            win.sample_count = len(matching)
            win.avg_views = round(sum(s.views for s in matching) / len(matching), 1)
            win.avg_retention_pct = round(sum(s.avg_view_percentage for s in matching) / len(matching), 1)
            # Adaptive score blends baseline prior with observed retention & views (capped smoothly)
            retention_bonus = (win.avg_retention_pct / 100.0) * 0.8
            view_bonus = min(win.avg_views / 2000.0, 0.7)
            win.priority_weight = round(0.8 + retention_bonus + view_bonus, 3)

        self.db.commit()

    def summarize_insights(self) -> dict[str, Any]:
        """Generate structured feedback for Agent A and Agent B."""
        snapshots = (
            self.db.query(AnalyticsSnapshot)
            .order_by(AnalyticsSnapshot.id.desc())
            .limit(50)
            .all()
        )
        if not snapshots:
            return {
                "status": "cold_start",
                "note": "No historical YouTube Analytics data yet; using US ET/PT test windows.",
                "top_formats": ["0.1s Clutch Twist", "Secret Mechanic Mythbust"],
                "avg_retention_pct": 0.0,
            }

        latest_by_video: dict[int, AnalyticsSnapshot] = {}
        for s in snapshots:
            latest_by_video.setdefault(s.video_id, s)

        vals = list(latest_by_video.values())
        avg_ret = round(sum(s.avg_view_percentage for s in vals) / len(vals), 1)
        avg_views = round(sum(s.views for s in vals) / len(vals), 1)
        best = max(vals, key=lambda s: (s.avg_view_percentage * 0.6 + min(s.views, 5000) * 0.02))
        best_video = self.db.query(ShortVideo).filter(ShortVideo.id == best.video_id).first()

        return {
            "status": "active",
            "tracked_videos": len(vals),
            "avg_retention_pct": avg_ret,
            "avg_views": avg_views,
            "best_performing_title": best_video.youtube_title if best_video else None,
            "best_publish_hour_et": best.publish_hour_et,
            "recommendation": (
                "Keep hooks under 1.8s and tight 1.8-2.8s beat cuts."
                if avg_ret < 70.0
                else "Retention strong; double down on loopable endings and similar game hooks."
            ),
        }
