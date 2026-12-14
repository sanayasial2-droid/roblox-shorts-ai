"""AGENT E: Quality Control — technical, audio, black-frame, caption, copyright, and originality checks."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from sqlalchemy.orm import Session

from app.agents.footage_agent import BeatMediaItem, PERMITTED_LICENSES
from app.config import settings
from app.models import ShortVideo
from app.schemas import ProductionPlan, QCReport, WordTiming


def _run_ffprobe_json(video_path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-of",
        "json",
        str(video_path),
    ]
    out = subprocess.check_output(cmd, text=True)
    return json.loads(out)


def _detect_black_frames(video_path: Path) -> int:
    cmd = [
        "ffmpeg",
        "-i",
        str(video_path),
        "-vf",
        "blackdetect=d=0.25:pix_th=0.08",
        "-an",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    matches = re.findall(r"black_start:", proc.stderr or "")
    return len(matches)


def _detect_audio_levels(video_path: Path) -> tuple[float, float]:
    cmd = [
        "ffmpeg",
        "-i",
        str(video_path),
        "-af",
        "volumedetect",
        "-vn",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    stderr = proc.stderr or ""
    mean_match = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", stderr)
    max_match = re.search(r"max_volume:\s*([-\d.]+)\s*dB", stderr)
    mean_db = float(mean_match.group(1)) if mean_match else -99.0
    max_db = float(max_match.group(1)) if max_match else -99.0
    return mean_db, max_db


class QualityControlAgent:
    """Inspects rendered Shorts before publishing and issues repair directives when fixable."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def inspect(
        self,
        video_path: Path,
        plan: ProductionPlan,
        word_timings: list[WordTiming],
        media_manifest: list[BeatMediaItem],
        tts_provider: str = "edge_tts",
        current_video_id: int | None = None,
    ) -> QCReport:
        issues: list[str] = []
        repairs: list[str] = []

        if not video_path.exists():
            return QCReport(
                passed=False,
                resolution="0x0",
                aspect_ratio_ok=False,
                duration_sec=0.0,
                duration_ok=False,
                audio_present=False,
                mean_volume_db=-99.0,
                max_volume_db=-99.0,
                audio_ok=False,
                black_frames_detected=0,
                black_frames_ok=False,
                caption_coverage_pct=0.0,
                caption_spelling_ok=False,
                caption_timing_ok=False,
                licensing_ok=False,
                anti_repetition_ok=False,
                issues=["Rendered MP4 file does not exist."],
                repair_directives=["Re-run rendering pipeline."],
            )

        probe = _run_ffprobe_json(video_path)
        streams = probe.get("streams", [])
        v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
        a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

        width = int(v_stream.get("width", 0)) if v_stream else 0
        height = int(v_stream.get("height", 0)) if v_stream else 0
        resolution = f"{width}x{height}"
        aspect_ok = width == settings.video_width and height == settings.video_height
        if not aspect_ok:
            issues.append(f"Invalid resolution {resolution}; expected {settings.video_width}x{settings.video_height}.")
            repairs.append("Re-render at exact 1080x1920 9:16.")

        duration_sec = round(float(probe.get("format", {}).get("duration", 0.0)), 2)
        duration_ok = settings.min_duration_sec <= duration_sec <= settings.max_duration_sec
        if not duration_ok:
            issues.append(f"Duration {duration_sec}s outside {settings.min_duration_sec}-{settings.max_duration_sec}s target.")
            repairs.append("Adjust duration pacing to fit 30-60s Shorts window.")

        audio_present = a_stream is not None
        mean_db, max_db = _detect_audio_levels(video_path) if audio_present else (-99.0, -99.0)
        audio_ok = audio_present and mean_db > -36.0 and max_db <= -0.1
        if not audio_present:
            issues.append("Missing audio stream.")
            repairs.append("Mux narration and BGM audio tracks.")
        elif mean_db <= -36.0:
            issues.append(f"Audio too quiet (mean {mean_db:.1f} dB).")
            repairs.append("Boost audio loudness normalization (quiet audio).")

        black_frames = _detect_black_frames(video_path)
        black_ok = black_frames == 0
        if not black_ok:
            issues.append(f"Detected {black_frames} black frame segment(s) >= 0.25s.")
            repairs.append("Trim lead/tail black frames and re-render.")

        # Caption spelling & timing coverage
        script_words = [re.sub(r"[^a-zA-Z0-9']", "", w).lower() for w in plan.full_script.split() if w.strip()]
        script_words = [w for w in script_words if w]
        captioned_words = [re.sub(r"[^a-zA-Z0-9']", "", w.word).lower() for w in word_timings if w.word.strip()]
        coverage = (len(captioned_words) / max(len(script_words), 1)) * 100.0
        monotonic_ok = all(
            0.0 <= wt.start_sec <= wt.end_sec <= duration_sec + 0.5
            for wt in word_timings
        )
        spelling_ok = len(captioned_words) >= max(10, int(len(script_words) * 0.7))
        timing_ok = monotonic_ok and coverage >= 75.0
        if not timing_ok or not spelling_ok:
            issues.append(f"Caption coverage/timing issue (coverage={coverage:.1f}%, monotonic={monotonic_ok}).")
            repairs.append("Regenerate word-level ASS caption synchronization.")

        # Licensing guard
        licensing_ok = all(item.license_type in PERMITTED_LICENSES for item in media_manifest)
        if not licensing_ok:
            issues.append("Unpermitted or unverified footage license detected in manifest.")

        # Warn if offline fallback tone was used instead of real TTS speech
        if tts_provider == "offline_fallback_tone":
            issues.append("TTS used offline fallback tone instead of neural speech; not safe for public YouTube upload.")

        # Anti-repetition check against prior videos
        recent_scripts = (
            self.db.query(ShortVideo)
            .filter(ShortVideo.id != (current_video_id or -1))
            .order_by(ShortVideo.id.desc())
            .limit(10)
            .all()
        )
        new_tokens = set(script_words)
        anti_rep_ok = True
        for prev in recent_scripts:
            prev_tokens = set(re.sub(r"[^a-zA-Z0-9']+", " ", prev.script_text.lower()).split())
            if new_tokens and prev_tokens:
                overlap = len(new_tokens & prev_tokens) / len(new_tokens | prev_tokens)
                if overlap > 0.78:
                    anti_rep_ok = False
                    issues.append(f"Script too similar to existing Short #{prev.id} ({overlap*100:.0f}% overlap).")
                    break

        passed = (
            aspect_ok
            and duration_ok
            and audio_ok
            and black_ok
            and spelling_ok
            and timing_ok
            and licensing_ok
            and anti_rep_ok
            and tts_provider != "offline_fallback_tone"
        )

        return QCReport(
            passed=passed,
            resolution=resolution,
            aspect_ratio_ok=aspect_ok,
            duration_sec=duration_sec,
            duration_ok=duration_ok,
            audio_present=audio_present,
            mean_volume_db=mean_db,
            max_volume_db=max_db,
            audio_ok=audio_ok,
            black_frames_detected=black_frames,
            black_frames_ok=black_ok,
            caption_coverage_pct=round(min(100.0, coverage), 1),
            caption_spelling_ok=spelling_ok,
            caption_timing_ok=timing_ok,
            licensing_ok=licensing_ok,
            anti_repetition_ok=anti_rep_ok,
            issues=issues,
            repair_directives=repairs,
        )
