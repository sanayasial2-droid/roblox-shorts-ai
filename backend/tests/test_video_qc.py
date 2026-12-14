"""Integration test: Render a real 1080x1920 Roblox Short and verify Agent E QC passes."""

from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agents.creative_director import CreativeDirector
from app.agents.footage_agent import FootageAgent
from app.agents.quality_control import QualityControlAgent
from app.agents.research_agent import ResearchAgent
from app.agents.video_editor import VideoEditorAgent
from app.database import Base
from app.services.llm_client import FreeLLMRouter


def test_end_to_end_render_and_qc(tmp_path: Path):
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()

    llm = FreeLLMRouter(db)
    research = ResearchAgent(db, llm).run()
    director = CreativeDirector(db, llm)
    concepts = director.generate_and_select_concepts(research, target_count=1)
    assert len(concepts) == 1

    plan = director.build_production_plan(concepts[0])
    work_dir = tmp_path / "render_work"
    manifest = FootageAgent(db).prepare_media_manifest(plan, work_dir=work_dir)
    assert len(manifest) == len(plan.beats)

    out_mp4 = tmp_path / "short_test.mp4"
    out_thumb = tmp_path / "short_test_thumb.jpg"
    editor = VideoEditorAgent()
    mp4_path, thumb_path, tts_res, total_dur = editor.render_short(
        plan=plan,
        media_manifest=manifest,
        work_dir=work_dir,
        output_mp4=out_mp4,
        output_thumb=out_thumb,
    )

    assert mp4_path.exists()
    assert thumb_path.exists()
    assert 30.0 <= total_dur <= 60.0

    qc = QualityControlAgent(db).inspect(
        video_path=mp4_path,
        plan=plan,
        word_timings=tts_res.word_timings,
        media_manifest=manifest,
        tts_provider=tts_res.provider,
    )
    assert qc.resolution == "1080x1920"
    assert qc.aspect_ratio_ok is True
    assert qc.duration_ok is True
    assert qc.audio_present is True
    assert qc.audio_ok is True
    assert qc.black_frames_ok is True
    assert qc.caption_timing_ok is True
    assert qc.licensing_ok is True
    if tts_res.provider != "offline_fallback_tone":
        assert qc.passed is True
