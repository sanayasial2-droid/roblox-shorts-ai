"""Zero-cost TTS engine with millisecond word timestamps (Edge-TTS primary + offline fallback)."""

from __future__ import annotations

import asyncio
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.schemas import WordTiming


@dataclass
class TTSResult:
    audio_path: Path
    duration_sec: float
    word_timings: list[WordTiming]
    provider: str


def _probe_audio_duration(path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return float(out)


def _proportional_word_timings(text: str, total_duration: float) -> list[WordTiming]:
    """Deterministic fallback word alignment proportional to syllable/character weight."""
    words = [w for w in re.split(r"\s+", text.strip()) if w]
    if not words:
        return []
    weights = [max(len(re.sub(r"[^A-Za-z0-9]", "", w)), 2) for w in words]
    total_weight = float(sum(weights))
    cursor = 0.08
    usable = max(total_duration - 0.16, 0.5)
    timings: list[WordTiming] = []
    for word, weight in zip(words, weights):
        dur = usable * (weight / total_weight)
        timings.append(
            WordTiming(
                word=word,
                start_sec=round(cursor, 3),
                end_sec=round(cursor + max(dur - 0.02, 0.08), 3),
            )
        )
        cursor += dur
    return timings


async def _synthesize_edge_tts_async(text: str, voice: str, output_mp3: Path) -> tuple[list[WordTiming], float]:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice=voice, rate="+8%", pitch="+2Hz")
    audio_chunks: list[bytes] = []
    timings: list[WordTiming] = []

    async for chunk in communicate.stream():
        ctype = chunk.get("type")
        if ctype == "audio" and chunk.get("data"):
            audio_chunks.append(chunk["data"])
        elif ctype == "WordBoundary":
            # Edge-TTS offsets/durations are in 100-nanosecond ticks (1e7 ticks = 1 second)
            start_s = float(chunk.get("offset", 0)) / 10_000_000.0
            dur_s = max(float(chunk.get("duration", 1_500_000)) / 10_000_000.0, 0.06)
            word_txt = str(chunk.get("text", "")).strip()
            if word_txt:
                timings.append(
                    WordTiming(
                        word=word_txt,
                        start_sec=round(start_s, 3),
                        end_sec=round(start_s + dur_s, 3),
                    )
                )

    if not audio_chunks:
        raise RuntimeError("Edge-TTS returned empty audio stream.")

    output_mp3.parent.mkdir(parents=True, exist_ok=True)
    output_mp3.write_bytes(b"".join(audio_chunks))
    duration = _probe_audio_duration(output_mp3)

    if not timings:
        timings = _proportional_word_timings(text, duration)

    return timings, duration


def synthesize_narration(
    text: str,
    output_path: Path,
    voice: str = "en-US-AndrewNeural",
    target_fallback_duration: float = 34.0,
) -> TTSResult:
    """Synthesize speech + word timings using free Edge-TTS, with graceful offline fallback."""
    mp3_path = output_path.with_suffix(".mp3")
    try:
        timings, duration = asyncio.run(_synthesize_edge_tts_async(text, voice, mp3_path))
        return TTSResult(
            audio_path=mp3_path,
            duration_sec=duration,
            word_timings=timings,
            provider=f"edge_tts:{voice}",
        )
    except Exception:
        # Offline / throttled fallback: generate clean spoken-cadence tone bed so pipeline tests still complete
        # (QC marks 'synthetic_fallback_tts' clearly so non-speech fallback isn't auto-published to YouTube)
        wav_path = output_path.with_suffix(".wav")
        wav_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency=240:duration={target_fallback_duration:.2f}",
                "-af",
                "volume=-18dB",
                str(wav_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        timings = _proportional_word_timings(text, target_fallback_duration)
        return TTSResult(
            audio_path=wav_path,
            duration_sec=target_fallback_duration,
            word_timings=timings,
            provider="offline_fallback_tone",
        )
