"""100% original CC0 procedural BGM and SFX synthesizer (zero copyright claims, offline-capable)."""

from __future__ import annotations

import math
import wave
from pathlib import Path
from typing import Literal

import numpy as np


SAMPLE_RATE = 44100


def _write_wav_stereo(path: Path, left: np.ndarray, right: np.ndarray, sr: int = SAMPLE_RATE) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    stereo = np.stack([left, right], axis=1)
    peak = float(np.max(np.abs(stereo))) if stereo.size else 1.0
    if peak > 0.95:
        stereo = stereo * (0.92 / peak)
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


def generate_sfx_pack(output_dir: Path) -> dict[str, Path]:
    """Generate crisp, punchy Shorts SFX wav files using procedural synthesis."""
    output_dir.mkdir(parents=True, exist_ok=True)
    sfx_paths: dict[str, Path] = {}

    # 1. Pop (UI / caption pop)
    dur = 0.14
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    freq = 420 + 680 * np.exp(-t * 32)
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    env = np.exp(-t * 28)
    pop = 0.75 * np.sin(phase) * env
    sfx_paths["pop"] = _write_wav_stereo(output_dir / "sfx_pop.wav", pop, pop)

    # 2. Whoosh (scene transition)
    dur = 0.34
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 1, len(t))
    # Smooth moving-average lowpass + bandpass sweep feel
    kernel = np.ones(18) / 18.0
    filtered = np.convolve(noise, kernel, mode="same")
    env = np.sin(np.pi * (t / dur)) ** 1.4
    tone = 0.25 * np.sin(2 * np.pi * (140 + 480 * (t / dur)) * t)
    whoosh_l = (filtered * 0.7 + tone) * env * 0.8
    whoosh_r = (np.roll(filtered, 80) * 0.7 + tone) * env * 0.8
    sfx_paths["whoosh"] = _write_wav_stereo(output_dir / "sfx_whoosh.wav", whoosh_l, whoosh_r)

    # 3. Boom (punchy sub-drop impact)
    dur = 0.55
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    freq = 135 * np.exp(-t * 6.5) + 38
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    env = np.exp(-t * 5.2)
    click = np.exp(-t * 95) * 0.45 * np.sin(2 * np.pi * 1100 * t)
    boom = np.tanh(1.6 * (np.sin(phase) * env + click)) * 0.85
    sfx_paths["boom"] = _write_wav_stereo(output_dir / "sfx_boom.wav", boom, boom)

    # 4. Chime (reward / discovery ding)
    dur = 0.48
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    env = np.exp(-t * 7.0)
    chime = (
        0.5 * np.sin(2 * np.pi * 880 * t)
        + 0.35 * np.sin(2 * np.pi * 1318.5 * t)
        + 0.25 * np.sin(2 * np.pi * 1760 * t)
    ) * env
    sfx_paths["chime"] = _write_wav_stereo(output_dir / "sfx_chime.wav", chime, chime * 0.95)

    # 5. Riser (tension build)
    dur = 0.65
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    freq = 220 * np.exp(t * 2.1)
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    env = (t / dur) ** 1.7 * np.exp(-np.maximum(t - 0.58, 0) * 20)
    riser = 0.6 * np.sin(phase) * env
    sfx_paths["riser"] = _write_wav_stereo(output_dir / "sfx_riser.wav", riser, riser)

    # 6. Glitch (plot twist / fail cut)
    dur = 0.22
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    step = (np.floor(t * 55) % 4)
    freq = 280 + step * 190
    sq = np.sign(np.sin(2 * np.pi * freq * t))
    env = np.exp(-t * 10.0)
    glitch_l = 0.45 * sq * env
    glitch_r = 0.45 * np.roll(sq, 120) * env
    sfx_paths["glitch"] = _write_wav_stereo(output_dir / "sfx_glitch.wav", glitch_l, glitch_r)

    return sfx_paths


def generate_background_music(
    output_path: Path,
    duration_sec: float,
    mood: Literal["hype_arcade", "mystery_synth", "chaos_meme", "victory_chill"] = "hype_arcade",
) -> Path:
    """Synthesize a clean, loopable, royalty-free stereo music bed matching the video mood."""
    n_samples = int(SAMPLE_RATE * max(duration_sec, 5.0))
    t = np.linspace(0, duration_sec, n_samples, endpoint=False)

    # Mood presets: BPM & chord progression frequencies (Hz)
    presets = {
        "hype_arcade": (128.0, [110.0, 130.81, 146.83, 164.81]),      # A2 C3 D3 E3 energetic minor
        "mystery_synth": (108.0, [98.0, 116.54, 130.81, 103.83]),     # G2 Bb2 C3 Ab2 suspenseful
        "chaos_meme": (138.0, [130.81, 155.56, 174.61, 196.0]),       # C3 Eb3 F3 G3 bouncy
        "victory_chill": (116.0, [130.81, 164.81, 196.0, 220.0]),     # C3 E3 G3 A3 uplifting
    }
    bpm, roots = presets.get(mood, presets["hype_arcade"])
    beat_dur = 60.0 / bpm

    beat_idx = np.floor(t / beat_dur).astype(int)
    bar_idx = (beat_idx // 4) % len(roots)
    beat_phase = (t % beat_dur) / beat_dur

    # Driving bassline
    bass_freq = np.array([roots[i] for i in bar_idx])
    bass_phase = 2 * np.pi * np.cumsum(bass_freq) / SAMPLE_RATE
    bass_env = np.exp(-((t % (beat_dur / 2)) / (beat_dur / 2)) * 3.2)
    bass = 0.36 * np.tanh(1.5 * np.sin(bass_phase)) * bass_env

    # Arpeggio lead
    arp_mults = [2.0, 2.5, 3.0, 4.0]
    sub_idx = np.floor(t / (beat_dur / 2)).astype(int) % len(arp_mults)
    arp_freq = bass_freq * np.array([arp_mults[i] for i in sub_idx])
    arp_phase = 2 * np.pi * np.cumsum(arp_freq) / SAMPLE_RATE
    arp_env = np.exp(-((t % (beat_dur / 2)) / (beat_dur / 2)) * 4.5)
    arp = 0.16 * (0.7 * np.sin(arp_phase) + 0.3 * np.sin(2 * arp_phase)) * arp_env

    # Soft kick on quarter beats + crisp hi-hat on off-beats
    kick_env = np.exp(-beat_phase * 14.0)
    kick_freq = 115 * np.exp(-beat_phase * 16.0) + 42
    kick_phase = 2 * np.pi * np.cumsum(kick_freq) / SAMPLE_RATE
    kick = 0.34 * np.sin(kick_phase) * kick_env

    rng = np.random.default_rng(7)
    offbeat = ((t + beat_dur / 2) % beat_dur) / beat_dur
    hat_env = np.exp(-offbeat * 42.0)
    hat = 0.08 * rng.normal(0, 1, n_samples) * hat_env

    # Warm stereo pad
    pad_l = 0.10 * np.sin(2 * np.pi * (bass_freq * 2.0) * t)
    pad_r = 0.10 * np.sin(2 * np.pi * (bass_freq * 2.01) * t)

    left = bass + kick + hat + pad_l + arp * 0.85
    right = bass + kick + hat + pad_r + np.roll(arp, 350) * 0.85

    # Gentle fade in / loop fade out
    fade_len = min(int(SAMPLE_RATE * 0.25), n_samples // 8)
    if fade_len > 0:
        ramp = np.linspace(0.0, 1.0, fade_len)
        left[:fade_len] *= ramp
        right[:fade_len] *= ramp
        left[-fade_len:] *= ramp[::-1]
        right[-fade_len:] *= ramp[::-1]

    return _write_wav_stereo(output_path, left, right)
