"""Secure YouTube Data API v3 & Analytics API integration with quota tracking and duplicate guards."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.config import settings
from app.models import QuotaUsage


PT_TZ = ZoneInfo("America/Los_Angeles")
YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


def _today_pt() -> str:
    return datetime.now(PT_TZ).strftime("%Y-%m-%d")


class YouTubeService:
    """Handles OAuth2 auth, scheduled Shorts uploads, and Analytics retrieval."""

    def __init__(self, db: Session | None = None) -> None:
        self.db = db

    @staticmethod
    def is_configured() -> bool:
        return bool(
            settings.youtube_client_id
            and settings.youtube_client_secret
            and settings.youtube_refresh_token
        )

    @staticmethod
    def build_oauth_authorize_url() -> str | None:
        """Generate Google OAuth2 consent URL without exposing client secrets."""
        if not (settings.youtube_client_id and settings.youtube_client_secret):
            return None
        from google_auth_oauthlib.flow import Flow

        client_config = {
            "web": {
                "client_id": settings.youtube_client_id,
                "client_secret": settings.youtube_client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        }
        flow = Flow.from_client_config(
            client_config,
            scopes=YOUTUBE_SCOPES,
            redirect_uri=settings.youtube_redirect_uri,
        )
        auth_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        return auth_url

    @staticmethod
    def exchange_code_for_refresh_token(code: str) -> str:
        """Exchange authorization code for an offline refresh token."""
        from google_auth_oauthlib.flow import Flow

        client_config = {
            "web": {
                "client_id": settings.youtube_client_id,
                "client_secret": settings.youtube_client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        }
        flow = Flow.from_client_config(
            client_config,
            scopes=YOUTUBE_SCOPES,
            redirect_uri=settings.youtube_redirect_uri,
        )
        flow.fetch_token(code=code)
        if not flow.credentials.refresh_token:
            raise RuntimeError("No refresh_token returned. Ensure prompt=consent and offline access.")
        return flow.credentials.refresh_token

    def _get_credentials(self):
        from google.oauth2.credentials import Credentials

        return Credentials(
            token=None,
            refresh_token=settings.youtube_refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=settings.youtube_client_id,
            client_secret=settings.youtube_client_secret,
            scopes=YOUTUBE_SCOPES,
        )

    def _track_quota(self, service: str, units: int, limit: int) -> None:
        if not self.db:
            return
        today = _today_pt()
        row = (
            self.db.query(QuotaUsage)
            .filter(QuotaUsage.usage_date == today, QuotaUsage.service_name == service)
            .first()
        )
        if not row:
            row = QuotaUsage(
                usage_date=today,
                service_name=service,
                units_used=units,
                units_limit=limit,
                requests_count=1,
            )
            self.db.add(row)
        else:
            row.units_used += units
            row.requests_count += 1
            row.units_limit = limit
        self.db.commit()

    def _can_upload_today(self) -> bool:
        if not self.db:
            return True
        today = _today_pt()
        row = (
            self.db.query(QuotaUsage)
            .filter(QuotaUsage.usage_date == today, QuotaUsage.service_name == "youtube_uploads")
            .first()
        )
        return (row.units_used if row else 0) < settings.youtube_daily_upload_cap

    def upload_scheduled_short(
        self,
        video_path: Path,
        title: str,
        description: str,
        tags: list[str],
        publish_at_utc: datetime,
        contains_synthetic_media: bool = True,
        thumbnail_path: Path | None = None,
    ) -> dict[str, Any]:
        """Upload vertical video via YouTube Data API v3 with private + publishAt scheduling."""
        if not self.is_configured():
            raise RuntimeError("YouTube OAuth2 credentials are not configured.")
        if not video_path.exists():
            raise FileNotFoundError(f"Rendered video missing: {video_path}")
        if not self._can_upload_today():
            raise RuntimeError("Daily YouTube upload safety cap reached.")

        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        creds = self._get_credentials()
        youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)

        if publish_at_utc.tzinfo is None:
            publish_at_utc = publish_at_utc.replace(tzinfo=timezone.utc)
        publish_iso = publish_at_utc.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        body = {
            "snippet": {
                "title": title[:100],
                "description": description[:5000],
                "tags": tags[:15],
                "categoryId": "20",  # Gaming
                "defaultLanguage": "en",
            },
            "status": {
                "privacyStatus": "private",  # Required for scheduled publishAt
                "publishAt": publish_iso,
                "selfDeclaredMadeForKids": False,
                "containsSyntheticMedia": contains_synthetic_media,
            },
        }

        media = MediaFileUpload(str(video_path), chunksize=4 * 1024 * 1024, resumable=True, mimetype="video/mp4")
        request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
        response = None
        while response is None:
            _, response = request.next_chunk()

        video_id = response["id"]
        # Track dedicated upload bucket (1 unit out of 100/day bucket; capped at 2/day by business rule)
        self._track_quota("youtube_uploads", 1, settings.youtube_daily_upload_cap)

        if thumbnail_path and thumbnail_path.exists():
            try:
                youtube.thumbnails().set(
                    videoId=video_id,
                    media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg"),
                ).execute()
                self._track_quota("youtube_data", 50, settings.youtube_daily_quota_cap)
            except Exception:
                # Some unverified/new channels lack custom thumbnail entitlement; non-fatal for Shorts
                pass

        return {
            "youtube_video_id": video_id,
            "youtube_url": f"https://www.youtube.com/shorts/{video_id}",
            "publish_at_utc": publish_iso,
        }

    def fetch_channel_and_video_analytics(self, video_ids: list[str]) -> dict[str, Any]:
        """Pull basic video stats (Data API) + retention/US geo metrics (Analytics API)."""
        if not self.is_configured():
            return {"configured": False, "videos": {}, "us_share_pct": None, "channel": {}}

        from googleapiclient.discovery import build

        creds = self._get_credentials()
        yt_data = build("youtube", "v3", credentials=creds, cache_discovery=False)
        yt_analytics = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)

        result: dict[str, Any] = {"configured": True, "videos": {}, "us_share_pct": None, "channel": {}}

        # Channel stats (1 unit)
        ch_resp = yt_data.channels().list(part="statistics,snippet", mine=True).execute()
        self._track_quota("youtube_data", 1, settings.youtube_daily_quota_cap)
        if ch_resp.get("items"):
            stats = ch_resp["items"][0].get("statistics", {})
            result["channel"] = {
                "title": ch_resp["items"][0].get("snippet", {}).get("title", ""),
                "subscribers": int(stats.get("subscriberCount", 0)),
                "views": int(stats.get("viewCount", 0)),
                "video_count": int(stats.get("videoCount", 0)),
            }

        # Batch video statistics (1 unit for up to 50 IDs)
        clean_ids = [vid for vid in video_ids if vid][:50]
        if clean_ids:
            v_resp = yt_data.videos().list(part="statistics", id=",".join(clean_ids)).execute()
            self._track_quota("youtube_data", 1, settings.youtube_daily_quota_cap)
            for item in v_resp.get("items", []):
                st = item.get("statistics", {})
                result["videos"][item["id"]] = {
                    "views": int(st.get("viewCount", 0)),
                    "likes": int(st.get("likeCount", 0)),
                    "comments": int(st.get("commentCount", 0)),
                }

        # Analytics API: last 28 days US share + per-video retention
        end_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        start_date = (datetime.now(timezone.utc) - timedelta(days=28)).strftime("%Y-%m-%d")

        try:
            geo = yt_analytics.reports().query(
                ids="channel==MINE",
                startDate=start_date,
                endDate=end_date,
                metrics="views",
                dimensions="country",
                sort="-views",
                maxResults=25,
            ).execute()
            self._track_quota("youtube_data", 1, settings.youtube_daily_quota_cap)
            rows = geo.get("rows", [])
            total_geo_views = sum(r[1] for r in rows) if rows else 0
            us_views = sum(r[1] for r in rows if r[0] == "US")
            if total_geo_views > 0:
                result["us_share_pct"] = round((us_views / total_geo_views) * 100.0, 2)
        except Exception:
            pass

        try:
            ret = yt_analytics.reports().query(
                ids="channel==MINE",
                startDate=start_date,
                endDate=end_date,
                metrics="views,engagedViews,averageViewDuration,averageViewPercentage,subscribersGained",
                dimensions="video",
                sort="-views",
                maxResults=50,
            ).execute()
            self._track_quota("youtube_data", 1, settings.youtube_daily_quota_cap)
            for row in ret.get("rows", []):
                vid = row[0]
                entry = result["videos"].setdefault(vid, {})
                entry.update(
                    {
                        "views": int(row[1]),
                        "engaged_views": int(row[2]),
                        "avg_view_duration_sec": float(row[3]),
                        "avg_view_percentage": float(row[4]),
                        "subscribers_gained": int(row[5]),
                    }
                )
        except Exception:
            pass

        return result
