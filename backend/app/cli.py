"""CLI runner for GitHub Actions cloud workflows and local verification."""

from __future__ import annotations

import argparse
import json

from app.agents.analytics_agent import AnalyticsAgent
from app.agents.orchestrator import PipelineOrchestrator
from app.database import SessionLocal, init_db


def main() -> None:
    parser = argparse.ArgumentParser(description="Autonomous Roblox Shorts AI CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Initialize database tables and default US schedule windows.")

    p_run = sub.add_parser("run-daily", help="Execute daily multi-agent Shorts production cycle.")
    p_run.add_argument("--count", type=int, default=2, help="Number of Shorts to target (1-2).")
    p_run.add_argument("--dry-run", action="store_true", help="Skip actual YouTube API upload while testing full render & QC.")
    p_run.add_argument("--force", action="store_true", help="Run even if automation_enabled is paused.")

    sub.add_parser("sync-analytics", help="Sync YouTube Analytics and rebalance US publishing windows.")

    args = parser.parse_args()
    init_db()

    with SessionLocal() as db:
        if args.command == "init-db":
            PipelineOrchestrator(db).ensure_defaults()
            print(json.dumps({"status": "initialized"}))
        elif args.command == "run-daily":
            job = PipelineOrchestrator(db).run_daily_cycle(
                target_count=args.count,
                dry_run=args.dry_run,
                force=args.force,
            )
            print(
                json.dumps(
                    {
                        "job_id": job.id,
                        "run_uuid": job.run_uuid,
                        "status": job.status,
                        "produced_count": job.produced_count,
                        "scheduled_count": job.scheduled_count,
                        "error_message": job.error_message,
                    },
                    indent=2,
                )
            )
        elif args.command == "sync-analytics":
            insights = AnalyticsAgent(db).sync_performance()
            print(json.dumps(insights, indent=2))


if __name__ == "__main__":
    main()
