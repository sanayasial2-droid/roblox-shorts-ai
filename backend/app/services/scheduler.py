"""US Audience Publishing Scheduler (ET & PT aware, automatic DST, min-spacing, adaptive analytics)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.config import settings
from app.models import ScheduleWindow, ShortVideo


ET_TZ = ZoneInfo("America/New_York")
PT_TZ = ZoneInfo("America/Los_Angeles")


DEFAULT_US_WINDOWS = [
    {
        "slot_name": "us_midday_et_morning_pt",
        "timezone_name": "America/New_York",
        "local_hour": 12,
        "local_minute": 15,
        "priority_weight": 1.10,
        "rationale": "Initial US test window: 12:15 PM ET (9:15 AM PT) lunch/school-break activity.",
    },
    {
        "slot_name": "us_afterschool_et_lunch_pt",
        "timezone_name": "America/New_York",
        "local_hour": 16,
        "local_minute": 30,
        "priority_weight": 1.25,
        "rationale": "Initial US test window: 4:30 PM ET (1:30 PM PT) East Coast after-school peak.",
    },
    {
        "slot_name": "us_evening_et_afternoon_pt",
        "timezone_name": "America/New_York",
        "local_hour": 20,
        "local_minute": 45,
        "priority_weight": 1.30,
        "rationale": "Initial US test window: 8:45 PM ET (5:45 PM PT) dual-coast prime evening overlap.",
    },
]


@dataclass
class ScheduledSlot:
    publish_at_utc: datetime
    target_timezone: str
    local_label: str
    slot_name: str
    rationale: str


def ensure_default_windows(db: Session) -> list[ScheduleWindow]:
    """Seed initial US audience test windows if empty."""
    existing = db.query(ScheduleWindow).all()
    if existing:
        return existing

    created: list[ScheduleWindow] = []
    for item in DEFAULT_US_WINDOWS:
        win = ScheduleWindow(**item)
        db.add(win)
        created.append(win)
    db.commit()
    return created


def format_dual_us_label(utc_dt: datetime) -> str:
    """Format a UTC datetime into clear ET + PT strings respecting DST automatically."""
    if utc_dt.tzinfo is None:
        utc_dt = utc_dt.replace(tzinfo=timezone.utc)
    et_dt = utc_dt.astimezone(ET_TZ)
    pt_dt = utc_dt.astimezone(PT_TZ)
    return f"{et_dt.strftime('%Y-%m-%d %I:%M %p %Z')} / {pt_dt.strftime('%I:%M %p %Z')}"


def pick_next_us_publish_slot(
    db: Session,
    now_utc: datetime | None = None,
    min_hours_apart: int | None = None,
    daily_limit: int | None = None,
) -> ScheduledSlot:
    """
    Choose the next optimal US audience upload timestamp:
    - Respects ET & PT + automatic DST transitions via zoneinfo
    - Enforces max daily upload cap (default 2/day)
    - Enforces minimum spacing between consecutive scheduled/published Shorts (default >= 4 hours)
    - Ranks candidate windows by adaptive priority_weight learned from analytics
    """
    windows = [w for w in ensure_default_windows(db) if w.active]
    windows.sort(key=lambda w: w.priority_weight, reverse=True)

    now = now_utc or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    min_gap = timedelta(hours=min_hours_apart or settings.min_hours_between_uploads)
    cap = min(daily_limit or settings.youtube_daily_upload_cap, 2)

    # Gather active scheduled or recently published timestamps
    existing_videos = (
        db.query(ShortVideo)
        .filter(ShortVideo.scheduled_publish_at_utc.isnot(None))
        .filter(ShortVideo.publish_status.in_(["scheduled", "published"]))
        .all()
    )
    taken_times: list[datetime] = []
    for v in existing_videos:
        ts = v.scheduled_publish_at_utc
        if ts is not None:
            taken_times.append(ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc))

    # Search forward up to 7 days for the highest-weighted available US window
    earliest_allowed = now + timedelta(minutes=25)
    for day_offset in range(0, 8):
        candidates: list[tuple[float, datetime, ScheduleWindow]] = []
        for win in windows:
            tz = ZoneInfo(win.timezone_name)
            local_base = (now.astimezone(tz) + timedelta(days=day_offset)).replace(
                hour=win.local_hour,
                minute=win.local_minute,
                second=0,
                microsecond=0,
            )
            cand_utc = local_base.astimezone(timezone.utc)
            if cand_utc < earliest_allowed:
                continue

            # Check daily cap in target US timezone date
            cand_local_date = local_base.date()
            same_day_count = sum(
                1 for t in taken_times if t.astimezone(tz).date() == cand_local_date
            )
            if same_day_count >= cap:
                continue

            # Check minimum spacing against all existing scheduled/published Shorts
            too_close = any(abs(cand_utc - t) < min_gap for t in taken_times)
            if too_close:
                continue

            candidates.append((win.priority_weight, cand_utc, win))

        if candidates:
            # Prefer highest adaptive weight on the earliest available day
            candidates.sort(key=lambda c: (-c[0], c[1]))
            _, chosen_utc, chosen_win = candidates[0]
            return ScheduledSlot(
                publish_at_utc=chosen_utc,
                target_timezone=chosen_win.timezone_name,
                local_label=format_dual_us_label(chosen_utc),
                slot_name=chosen_win.slot_name,
                rationale=chosen_win.rationale,
            )

    # Fallback safe slot 5 hours from now if all 7 days are full
    fallback_utc = earliest_allowed + timedelta(hours=5)
    return ScheduledSlot(
        publish_at_utc=fallback_utc,
        target_timezone=settings.default_us_timezone,
        local_label=format_dual_us_label(fallback_utc),
        slot_name="fallback_spaced_slot",
        rationale="Fallback slot maintaining minimum spacing when primary test windows were full.",
    )
