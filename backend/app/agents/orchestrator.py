"""Central Orchestrator — fault-tolerant daily production state machine across Agents A through G."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.agents.analytics_agent import AnalyticsAgent
from app.agents.creative_director import CreativeDirector
from app.agents.footage_agent import FootageAgent
from app.agents.publisher_agent import PublisherAgent
from app.agents.quality_control import QualityControlAgent
from app.agents.research_agent import ResearchAgent
from app.agents.video_editor import VideoEditorAgent
from app.config import settings
from app.models import AgentLog, JobRun, ShortVideo, SystemSettings
from app.schemas import ProductionPlan
from app.services.llm_client import FreeLLMRouter
from app.services.scheduler import ensure_default_windows
from app.services.storage import StorageManager


class PipelineOrchestrator:
    """Coordinates Agents A-G with crash-safe checkpoints, bounded retries, and quality gates."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.llm = FreeLLMRouter(db)
        self.storage = StorageManager(self._effective_storage_provider())
        self.researcher = ResearchAgent(db, self.llm)
        self.director = CreativeDirector(db, self.llm)
        self.footage = FootageAgent(db)
        self.editor = VideoEditorAgent()
        self.qc = QualityControlAgent(db)
        self.publisher = PublisherAgent(db, self.llm)
        self.analytics = AnalyticsAgent(db)

    def _effective_storage_provider(self) -> str:
        sys_cfg = self.db.query(SystemSettings).first()
        return (sys_cfg.storage_provider if sys_cfg else settings.storage_provider) or "local"

    def _log(
        self,
        job: JobRun | None,
        agent_name: str,
        task_name: str,
        message: str,
        level: str = "INFO",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        entry = AgentLog(
            job_run_id=job.id if job else None,
            agent_name=agent_name,
            level=level,
            task_name=task_name,
            message=message,
            metadata_json=metadata or {},
        )
        self.db.add(entry)
        self.db.commit()

    def ensure_defaults(self) -> SystemSettings:
        ensure_default_windows(self.db)
        cfg = self.db.query(SystemSettings).first()
        if not cfg:
            cfg = SystemSettings(
                id=1,
                automation_enabled=settings.automation_enabled,
                daily_upload_limit=settings.youtube_daily_upload_cap,
                publishing_frequency="2_per_day",
                primary_timezone=settings.default_us_timezone,
                min_hours_apart=settings.min_hours_between_uploads,
                zero_budget_locked=True,
                storage_provider=settings.storage_provider,
            )
            self.db.add(cfg)
            self.db.commit()
            self.db.refresh(cfg)
        return cfg

    def run_daily_cycle(
        self,
        target_count: int | None = None,
        dry_run: bool = False,
        force: bool = False,
    ) -> JobRun:
        """Execute the 15-step daily production & analytics workflow."""
        cfg = self.ensure_defaults()
        if not cfg.automation_enabled and not force:
            job = JobRun(
                run_uuid=str(uuid.uuid4())[:12],
                job_type="daily_production",
                status="completed",
                current_stage="skipped_paused",
                current_agent="Orchestrator",
                target_count=0,
                finished_at=datetime.now(timezone.utc),
            )
            self.db.add(job)
            self.db.commit()
            self._log(job, "Orchestrator", "check_automation", "Automation is paused in Settings; skipping run.")
            return job

        desired = min(target_count or cfg.daily_upload_limit, 2)
        job = JobRun(
            run_uuid=str(uuid.uuid4())[:12],
            job_type="daily_production",
            status="running",
            current_stage="analytics_sync",
            current_agent="Agent G (Analytics)",
            target_count=desired,
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        try:
            # Step 14-15 first: Sync & summarize prior performance so today's hooks improve
            self._log(job, "Agent G (Analytics)", "sync_performance", "Analyzing previous Shorts performance & retention.")
            insights = self.analytics.sync_performance()

            # Step 2: Research trends
            job.current_stage = "research"
            job.current_agent = "Agent A (Research)"
            self.db.commit()
            research = self.researcher.run(analytics_insights=insights)
            self._log(
                job,
                "Agent A (Research)",
                "trend_scan",
                research.raw_summary,
                metadata={"provider": research.provider_used, "games_count": len(research.trending_games)},
            )

            # Step 3-5: Generate, score, and select top concepts
            job.current_stage = "creative_direction"
            job.current_agent = "Agent B (Creative Director)"
            self.db.commit()
            concepts = self.director.generate_and_select_concepts(
                research=research,
                target_count=desired,
                analytics_insights=insights,
            )
            self._log(
                job,
                "Agent B (Creative Director)",
                "concept_selection",
                f"Selected {len(concepts)} original concept(s) after scoring & deduplication.",
                metadata={"concept_ids": [c.id for c in concepts]},
            )

            if not concepts:
                job.status = "partial"
                job.current_stage = "no_quality_concepts"
                job.finished_at = datetime.now(timezone.utc)
                self.db.commit()
                return job

            today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            produced = 0
            scheduled = 0

            for slot_idx, concept in enumerate(concepts):
                # Crash-safe idempotency key per concept + date
                idem_key = hashlib.sha256(f"{today_str}:{concept.id}:{concept.similarity_hash}".encode()).hexdigest()[:40]
                existing_vid = self.db.query(ShortVideo).filter(ShortVideo.idempotency_key == idem_key).first()
                if existing_vid and existing_vid.youtube_video_id:
                    self._log(job, "Orchestrator", "idempotency_skip", f"Short #{existing_vid.id} already uploaded; skipping.")
                    continue

                # Step 6: ProductionPlan
                job.current_stage = f"plan_slot_{slot_idx + 1}"
                job.current_agent = "Agent B (Creative Director)"
                self.db.commit()
                plan = self.director.build_production_plan(concept)

                video = existing_vid or ShortVideo(
                    concept_id=concept.id,
                    idempotency_key=idem_key,
                    script_text=plan.full_script,
                    production_plan=plan.model_dump(),
                    contains_synthetic_media=plan.contains_synthetic_media,
                )
                if not existing_vid:
                    self.db.add(video)
                    self.db.commit()
                    self.db.refresh(video)

                # Step 7: Footage Agent
                job.current_stage = f"footage_slot_{slot_idx + 1}"
                job.current_agent = "Agent C (Footage)"
                self.db.commit()
                work_dir = settings.render_dir / f"short_{video.id}"
                manifest = self.footage.prepare_media_manifest(plan, work_dir=work_dir)
                self._log(
                    job,
                    "Agent C (Footage)",
                    "media_manifest",
                    f"Prepared {len(manifest)} licensed beat clip(s) for '{concept.roblox_game}'.",
                )

                # Step 8-10: Video Editor + Quality Control with automatic repair loop
                passed_qc = False
                repairs: list[str] = []
                for attempt in range(settings.max_qc_repairs + 1):
                    job.current_stage = f"render_slot_{slot_idx + 1}_try_{attempt + 1}"
                    job.current_agent = "Agent D (Video Editor)"
                    self.db.commit()

                    out_mp4 = settings.export_dir / f"short_{video.id}.mp4"
                    out_thumb = settings.export_dir / f"short_{video.id}_thumb.jpg"
                    mp4_path, thumb_path, tts_res, total_dur = self.editor.render_short(
                        plan=plan,
                        media_manifest=manifest,
                        work_dir=work_dir,
                        output_mp4=out_mp4,
                        output_thumb=out_thumb,
                        repair_directives=repairs or None,
                    )

                    video.video_local_path = str(mp4_path)
                    video.thumbnail_local_path = str(thumb_path)
                    video.duration_sec = round(total_dur, 2)
                    video.caption_segments = [w.model_dump() for w in tts_res.word_timings]

                    # Backup metadata JSON alongside rendered video for crash recovery
                    meta_backup = settings.export_dir / f"short_{video.id}_metadata.json"
                    meta_backup.write_text(
                        json.dumps({"video_id": video.id, "plan": plan.model_dump()}, indent=2),
                        encoding="utf-8",
                    )

                    # Agent E Quality Inspection
                    job.current_stage = f"qc_slot_{slot_idx + 1}_try_{attempt + 1}"
                    job.current_agent = "Agent E (Quality Control)"
                    self.db.commit()

                    qc_report = self.qc.inspect(
                        video_path=mp4_path,
                        plan=plan,
                        word_timings=tts_res.word_timings,
                        media_manifest=manifest,
                        tts_provider=tts_res.provider,
                        current_video_id=video.id,
                    )
                    video.qc_report = qc_report.model_dump()
                    video.repair_attempts = attempt

                    if qc_report.passed:
                        video.qc_status = "repaired" if attempt > 0 else "passed"
                        video.publish_status = "qc_passed"
                        passed_qc = True
                        self._log(
                            job,
                            "Agent E (Quality Control)",
                            "qc_pass",
                            f"Short #{video.id} passed QC ({qc_report.resolution}, {qc_report.duration_sec}s, {qc_report.mean_volume_db} dB).",
                        )
                        break
                    else:
                        repairs = qc_report.repair_directives
                        self._log(
                            job,
                            "Agent E (Quality Control)",
                            "qc_retry",
                            f"Short #{video.id} QC issues on attempt {attempt + 1}: {qc_report.issues}",
                            level="WARNING",
                        )

                if not passed_qc:
                    video.qc_status = "rejected"
                    video.publish_status = "rejected"
                    concept.status = "rejected"
                    self.db.commit()
                    self._log(
                        job,
                        "Agent E (Quality Control)",
                        "qc_reject",
                        f"Rejected Short #{video.id} after {settings.max_qc_repairs + 1} attempts rather than publishing poor quality.",
                        level="ERROR",
                    )
                    continue

                # Remote storage backup (Cloudinary / Google Drive / Local)
                video.video_remote_url = self.storage.upload_file(Path(video.video_local_path), resource_type="video")
                if video.thumbnail_local_path:
                    video.thumbnail_remote_url = self.storage.upload_file(Path(video.thumbnail_local_path), resource_type="image")
                produced += 1

                # Step 11-12: Metadata + YouTube Upload & US Scheduling
                job.current_stage = f"publish_slot_{slot_idx + 1}"
                job.current_agent = "Agent F (YouTube Publisher)"
                self.db.commit()
                try:
                    self.publisher.schedule_and_publish(video, plan=plan, dry_run=dry_run)
                    concept.status = "produced"
                    if video.publish_status == "scheduled":
                        scheduled += 1
                    self._log(
                        job,
                        "Agent F (YouTube Publisher)",
                        "publish_schedule",
                        f"Short #{video.id} status={video.publish_status} slot='{video.scheduled_local_label}'",
                        metadata={"youtube_id": video.youtube_video_id},
                    )
                except Exception as pub_err:
                    self._log(
                        job,
                        "Agent F (YouTube Publisher)",
                        "publish_error",
                        f"Upload failed safely (file & DB preserved for retry): {pub_err}",
                        level="ERROR",
                    )

            job.produced_count = produced
            job.scheduled_count = scheduled
            job.current_stage = "completed"
            job.current_agent = "Orchestrator"
            job.status = "completed" if produced > 0 else "partial"
            job.finished_at = datetime.now(timezone.utc)
            self.db.commit()
            return job

        except Exception as exc:
            job.status = "failed"
            job.error_message = str(exc)[:1000]
            job.finished_at = datetime.now(timezone.utc)
            self.db.commit()
            self._log(job, "Orchestrator", "pipeline_crash", f"Pipeline failed: {exc}", level="ERROR")
            raise
