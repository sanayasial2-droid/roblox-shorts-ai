"""Tests for FastAPI endpoints, duplicate upload prevention, and ₹0 budget constraints."""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agents.publisher_agent import PublisherAgent
from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.models import ShortVideo
from app.schemas import ProductionPlan, VisualBeat
from app.services.llm_client import FreeLLMRouter


def _override_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


def test_zero_budget_strictly_enforced():
    assert settings.enforce_zero_budget is True
    assert settings.allow_paid_apis is False


def test_api_endpoints_smoke():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine)

    def _get_test_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _get_test_db
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    assert client.get("/api/overview").status_code == 200
    assert client.get("/api/content").status_code == 200
    assert client.get("/api/analytics").status_code == 200
    assert client.get("/api/agents").status_code == 200
    assert client.get("/api/settings").status_code == 200

    res = client.patch("/api/settings", json={"daily_upload_limit": 1, "min_hours_apart": 5})
    assert res.status_code == 200
    assert res.json()["daily_upload_limit"] == 1
    assert res.json()["min_hours_apart"] == 5
    app.dependency_overrides.clear()


def test_duplicate_upload_guard_and_qc_gate():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    pub = PublisherAgent(db, FreeLLMRouter(db))

    plan = ProductionPlan(
        title_seed="Test Short",
        roblox_game="DOORS",
        format_archetype="0.1s Clutch Twist",
        hook_text="Wait for it",
        full_script="Wait for it",
        loop_ending="Loop",
        beats=[
            VisualBeat(beat_index=0, start_sec=0.0, end_sec=3.5, narration="Wait for it")
        ],
    )

    # 1. Already uploaded video must never re-upload
    already = ShortVideo(
        idempotency_key="dup1",
        script_text="Wait for it",
        qc_status="passed",
        youtube_video_id="yt_existing_123",
        publish_status="scheduled",
    )
    db.add(already)
    db.commit()
    out = pub.schedule_and_publish(already, plan=plan, dry_run=False)
    assert out.youtube_video_id == "yt_existing_123"

    # 2. Failed QC video must be blocked from publishing
    bad = ShortVideo(
        idempotency_key="bad1",
        script_text="Bad",
        qc_status="rejected",
        publish_status="rejected",
    )
    db.add(bad)
    db.commit()
    try:
        pub.schedule_and_publish(bad, plan=plan, dry_run=True)
        assert False, "Expected RuntimeError for rejected QC video"
    except RuntimeError as exc:
        assert "QC status" in str(exc)
