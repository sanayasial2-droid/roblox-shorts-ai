"""Tests for US Audience Publishing Scheduler (ET/PT DST, spacing, daily cap, adaptive weights)."""

from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import ScheduleWindow, ShortVideo
from app.services.scheduler import format_dual_us_label, pick_next_us_publish_slot


def _make_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_dst_summer_vs_winter_conversion():
    # Winter (EST = UTC-5, PST = UTC-8)
    winter_utc = datetime(2026, 1, 15, 17, 15, tzinfo=timezone.utc)
    winter_label = format_dual_us_label(winter_utc)
    assert "EST" in winter_label and "PST" in winter_label
    assert "12:15 PM EST" in winter_label

    # Summer (EDT = UTC-4, PDT = UTC-7)
    summer_utc = datetime(2026, 7, 15, 16, 15, tzinfo=timezone.utc)
    summer_label = format_dual_us_label(summer_utc)
    assert "EDT" in summer_label and "PDT" in summer_label
    assert "12:15 PM EDT" in summer_label


def test_min_spacing_and_daily_cap():
    db = _make_db()
    now_utc = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)

    slot1 = pick_next_us_publish_slot(db, now_utc=now_utc, min_hours_apart=4, daily_limit=2)
    db.add(
        ShortVideo(
            idempotency_key="slot1",
            script_text="test1",
            publish_status="scheduled",
            scheduled_publish_at_utc=slot1.publish_at_utc,
        )
    )
    db.commit()

    slot2 = pick_next_us_publish_slot(db, now_utc=now_utc, min_hours_apart=4, daily_limit=2)
    gap_hours = abs((slot2.publish_at_utc - slot1.publish_at_utc).total_seconds()) / 3600.0
    assert gap_hours >= 4.0

    db.add(
        ShortVideo(
            idempotency_key="slot2",
            script_text="test2",
            publish_status="scheduled",
            scheduled_publish_at_utc=slot2.publish_at_utc,
        )
    )
    db.commit()

    # Third slot must roll over to the next US calendar day because daily_limit=2
    slot3 = pick_next_us_publish_slot(db, now_utc=now_utc, min_hours_apart=4, daily_limit=2)
    assert slot3.publish_at_utc.date() > slot1.publish_at_utc.date()
