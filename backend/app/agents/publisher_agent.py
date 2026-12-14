"""AGENT F: YouTube Publishing Agent — metadata SEO, duplicate prevention, US scheduling, and secure OAuth upload."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.models import ShortVideo, SystemSettings
from app.schemas import ProductionPlan
from app.services.llm_client import FreeLLMRouter
from app.services.scheduler import pick_next_us_publish_slot
from app.services.youtube_service import YouTubeService


class PublisherAgent:
    """Prepares compliant metadata, enforces duplicate guards, and schedules uploads via YouTube Data API v3."""

    def __init__(self, db: Session, llm: FreeLLMRouter) -> None:
        self.db = db
        self.llm = llm
        self.yt = YouTubeService(db)

    def generate_metadata(self, plan: ProductionPlan) -> tuple[str, str, list[str]]:
        """Create punchy Shorts title, transparent description, and hashtags."""
        system_prompt = (
            "You are Agent F (YouTube Shorts Packaging Specialist for US Roblox viewers). "
            "Write a high-CTR, accurate, non-clickbait title <= 90 chars including #Shorts, "
            "a concise 2-3 sentence description with AI/synthetic media transparency note, and 6 hashtags. "
            "Return strict JSON: {\"title\": str, \"description\": str, \"hashtags\": [str]}"
        )
        user_prompt = (
            f"Seed title: {plan.title_seed}\n"
            f"Roblox game: {plan.roblox_game}\n"
            f"Hook: {plan.hook_text}\n"
            f"Format: {plan.format_archetype}"
        )
        llm_data, _ = self.llm.generate_json(system_prompt, user_prompt)

        if llm_data and llm_data.get("title"):
            title = str(llm_data["title"]).strip()
            if "#shorts" not in title.lower():
                title = f"{title[:88]} #Shorts"
            desc = str(llm_data.get("description", "")).strip()
            tags = [str(t).strip() for t in llm_data.get("hashtags", []) if str(t).strip()]
        else:
            clean_game = re.sub(r"[^A-Za-z0-9]", "", plan.roblox_game) or "Roblox"
            title = f"{plan.title_seed[:88]} #Shorts"
            desc = (
                f"{plan.hook_text}\n\n"
                f"Game: {plan.roblox_game} | Format: {plan.format_archetype}\n"
                "Note: Narration and motion visuals in this video include AI-assisted / synthetic media."
            )
            tags = ["#Shorts", "#Roblox", "#RobloxShorts", f"#{clean_game}", "#Gaming", "#RobloxMeme"]

        if "synthetic" not in desc.lower() and plan.contains_synthetic_media:
            desc += "\n\nDisclosure: Features AI-generated voiceover and synthetic motion graphics."

        clean_tags = [t if t.startswith("#") else f"#{t}" for t in tags][:10]
        return title[:100], desc[:4800], clean_tags

    def schedule_and_publish(self, video: ShortVideo, plan: ProductionPlan, dry_run: bool = False) -> ShortVideo:
        """Idempotently schedule & upload a QC-passed Short to YouTube."""
        # Hard duplicate guard
        if video.youtube_video_id:
            return video
        if video.qc_status not in ("passed", "repaired"):
            raise RuntimeError(f"Refusing to publish Short #{video.id} because QC status is '{video.qc_status}'.")

        title, desc, hashtags = self.generate_metadata(plan)
        video.youtube_title = title
        video.youtube_description = desc
        video.youtube_hashtags = hashtags

        sys_cfg = self.db.query(SystemSettings).first()
        slot = pick_next_us_publish_slot(
            self.db,
            min_hours_apart=sys_cfg.min_hours_apart if sys_cfg else None,
            daily_limit=sys_cfg.daily_upload_limit if sys_cfg else None,
        )
        video.scheduled_publish_at_utc = slot.publish_at_utc
        video.target_us_timezone = slot.target_timezone
        video.scheduled_local_label = slot.local_label

        if dry_run or not self.yt.is_configured():
            video.publish_status = "scheduled" if dry_run else "ready_for_oauth"
            video.last_error = (
                None if dry_run else "YouTube OAuth2 not connected yet; video rendered, QC-passed, and slot reserved."
            )
            self.db.commit()
            self.db.refresh(video)
            return video

        video.upload_attempts += 1
        try:
            res = self.yt.upload_scheduled_short(
                video_path=Path(video.video_local_path or ""),
                title=title,
                description=desc,
                tags=[t.lstrip("#") for t in hashtags],
                publish_at_utc=slot.publish_at_utc,
                contains_synthetic_media=video.contains_synthetic_media,
                thumbnail_path=Path(video.thumbnail_local_path) if video.thumbnail_local_path else None,
            )
            video.youtube_video_id = res["youtube_video_id"]
            video.youtube_url = res["youtube_url"]
            video.publish_status = "scheduled"
            video.last_error = None
        except Exception as exc:
            video.publish_status = "failed"
            video.last_error = str(exc)[:500]
            self.db.commit()
            raise

        self.db.commit()
        self.db.refresh(video)
        return video
