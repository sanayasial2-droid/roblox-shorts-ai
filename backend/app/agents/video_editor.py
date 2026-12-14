"""AGENT D: Video Editor — 1080x1920 Shorts engine with beat-synced cuts, camera motion, HUD overlays, karaoke ASS subs, SFX & ducked BGM."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Sequence

from PIL import Image, ImageDraw, ImageFont

from app.agents.footage_agent import BeatMediaItem
from app.config import settings
from app.schemas import ProductionPlan, VisualBeat, WordTiming
from app.services.audio_synth import generate_background_music, generate_sfx_pack
from app.services.tts_engine import TTSResult, synthesize_narration


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for c in (
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def _format_ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    cs = int(round((seconds - math.floor(seconds)) * 100))
    if cs >= 100:
        secs += 1
        cs -= 100
    return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"


def build_karaoke_ass(word_timings: Sequence[WordTiming], output_ass: Path, font_name: str = "Arial") -> Path:
    """
    Generate an ASS subtitle track with 2-3 word energetic Shorts bursts,
    active-word yellow pop highlighting, and safe vertical placement.
    """
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ShortsKaraoke,{font_name},64,&H0000E6FF,&H00FFFFFF,&H00101018,&H80000000,-1,0,0,0,100,100,1.2,0,1,6,3,2,90,90,410,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    # Group words into 2-3 word / max ~18-char chunks for punchy Shorts reading rhythm without edge clipping
    groups: list[list[WordTiming]] = []
    buf: list[WordTiming] = []
    buf_chars = 0
    for wt in word_timings:
        clean_len = len(wt.word.replace("—", " "))
        if buf and (len(buf) >= 3 or buf_chars + clean_len + 1 > 18):
            groups.append(buf)
            buf = []
            buf_chars = 0
        buf.append(wt)
        buf_chars += clean_len + 1
        ends_sentence = wt.word.endswith((".", "!", "?", "—", ","))
        if ends_sentence and len(buf) >= 2:
            groups.append(buf)
            buf = []
            buf_chars = 0
    if buf:
        groups.append(buf)

    lines: list[str] = [header]
    for grp in groups:
        g_start = max(0.0, grp[0].start_sec)
        g_end = max(g_start + 0.25, grp[-1].end_sec + 0.08)
        parts: list[str] = []
        for idx, wt in enumerate(grp):
            next_start = grp[idx + 1].start_sec if idx + 1 < len(grp) else g_end
            dur_cs = max(8, int(round((max(wt.end_sec, next_start) - wt.start_sec) * 100)))
            safe_word = wt.word.replace("{", "").replace("}", "").replace("\\", "").replace("—", " ").upper()
            parts.append(f"{{\\kf{dur_cs}}}{safe_word}")
        text = "{\\fscx110\\fscy110\\t(0,90,\\fscx100\\fscy100)}" + " ".join(parts)
        lines.append(
            f"Dialogue: 0,{_format_ass_time(g_start)},{_format_ass_time(g_end)},ShortsKaraoke,,0,0,0,,{text}"
        )

    output_ass.parent.mkdir(parents=True, exist_ok=True)
    output_ass.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_ass


def _render_hud_overlay_png(
    output_png: Path,
    game_name: str,
    beat: VisualBeat,
    is_opening: bool,
    is_ending: bool,
) -> Path:
    """Create a sharp, consistent-brand 1080x1920 transparent RGBA HUD overlay for a beat."""
    w, h = 1080, 1920
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")

    f_pill = _load_font(32)
    f_badge = _load_font(40)
    f_hook = _load_font(54)
    f_chat = _load_font(34)

    # 1. Consistent top-center Brand / Game Pill (inside safe top margin below status bar)
    pill_text = f"ROBLOX  •  {game_name.upper()[:24]}"
    bbox = draw.textbbox((0, 0), pill_text, font=f_pill)
    pw = (bbox[2] - bbox[0]) + 72
    px0 = (w - pw) // 2
    draw.rounded_rectangle([px0, 92, px0 + pw, 154], radius=30, fill=(15, 23, 42, 215), outline=(56, 189, 248, 240), width=3)
    draw.ellipse([px0 + 22, 114, px0 + 38, 130], fill=(34, 211, 238, 255))
    draw.text((px0 + 50, 105), pill_text, font=f_pill, fill=(248, 250, 252, 255))

    # 2. Beat HUD Badge (top-left/center action indicator)
    if beat.hud_badge:
        btxt = beat.hud_badge.upper()
        bb = draw.textbbox((0, 0), btxt, font=f_badge)
        bw = (bb[2] - bb[0]) + 56
        bx0 = (w - bw) // 2
        draw.rounded_rectangle([bx0, 174, bx0 + bw, 242], radius=16, fill=(239, 68, 68, 235), outline=(255, 255, 255, 230), width=3)
        draw.text((bx0 + 28, 186), btxt, font=f_badge, fill=(255, 255, 255, 255))

    # 3. Opening Hook Card or On-Screen Emphasis Banner
    banner = beat.on_screen_hook or (beat.narration[:36] + "..." if is_opening else "")
    if banner:
        b_upper = banner.upper()
        bb = draw.textbbox((0, 0), b_upper, font=f_hook)
        tw = min(960, (bb[2] - bb[0]) + 72)
        tx0 = (w - tw) // 2
        y_pos = 278 if beat.hud_badge else 200
        fill_col = (250, 204, 21, 245) if is_opening else (15, 23, 42, 225)
        txt_col = (15, 23, 42, 255) if is_opening else (255, 230, 0, 255)
        draw.rounded_rectangle([tx0, y_pos, tx0 + tw, y_pos + 92], radius=22, fill=fill_col, outline=(255, 255, 255, 240), width=4)
        # Center text inside banner
        inner_w = bb[2] - bb[0]
        draw.text((w // 2 - min(inner_w, 880) // 2, y_pos + 16), b_upper[:30], font=f_hook, fill=txt_col)

    # 4. Roblox-style Chat Bubble
    if beat.chat_bubble:
        ctxt = beat.chat_bubble
        cb = draw.textbbox((0, 0), ctxt, font=f_chat)
        cw = min(840, (cb[2] - cb[0]) + 52)
        draw.rounded_rectangle([68, 1210, 68 + cw, 1282], radius=18, fill=(15, 23, 42, 210), outline=(148, 163, 184, 180), width=2)
        draw.text((92, 1226), ctxt[:42], font=f_chat, fill=(241, 245, 249, 255))

    # 5. Loopable Ending Visual Prompt
    if is_ending:
        etxt = "WATCH THE START AGAIN ↻"
        eb = draw.textbbox((0, 0), etxt, font=f_badge)
        ew = (eb[2] - eb[0]) + 64
        ex0 = (w - ew) // 2
        draw.rounded_rectangle([ex0, 1180, ex0 + ew, 1254], radius=24, fill=(16, 185, 129, 235), outline=(255, 255, 255, 240), width=3)
        draw.text((ex0 + 32, 1194), etxt, font=f_badge, fill=(255, 255, 255, 255))

    output_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_png, "PNG")
    return output_png


def _camera_filter_expr(motion: str, dur: float) -> str:
    """Fast CPU-friendly dynamic scale+crop motion filter producing exact 1080x1920 frames."""
    d = max(dur, 0.5)
    # Pre-scale input cleanly into 1280x2276 canvas so every crop/pan/shake has full headroom
    if motion == "punch_in":
        return (
            f"scale=w='trunc(1080*(1+0.15*min(t/{d:.2f},1))/2)*2':h='trunc(1920*(1+0.15*min(t/{d:.2f},1))/2)*2':eval=frame,"
            "crop=1080:1920:(iw-1080)/2:(ih-1920)/2"
        )
    if motion == "zoom_out":
        return (
            f"scale=w='trunc(1080*(1.18-0.18*min(t/{d:.2f},1))/2)*2':h='trunc(1920*(1.18-0.18*min(t/{d:.2f},1))/2)*2':eval=frame,"
            "crop=1080:1920:(iw-1080)/2:(ih-1920)/2"
        )
    if motion == "shake":
        return (
            "scale=1160:2062:force_original_aspect_ratio=increase,"
            "crop=1160:2062:(iw-1160)/2:(ih-2062)/2,"
            "crop=1080:1920:x='40+18*sin(t*44)':y='71+14*cos(t*51)'"
        )
    if motion == "whip_pan":
        return (
            "scale=1240:2204:force_original_aspect_ratio=increase,"
            "crop=1240:2204:(iw-1240)/2:(ih-2204)/2,"
            f"crop=1080:1920:x='160*(1-min(t/0.45,1))':y='142'"
        )
    if motion == "ken_burns":
        return (
            "scale=1200:2134:force_original_aspect_ratio=increase,"
            "crop=1200:2134:(iw-1200)/2:(ih-2134)/2,"
            f"crop=1080:1920:x='60*(0.5+0.5*sin(t/{d:.2f}*3.14))':y='107*(t/{d:.2f})'"
        )
    # static_pop
    return "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"


class VideoEditorAgent:
    """Renders polished 1080x1920 Shorts following Agent B's ProductionPlan."""

    def render_short(
        self,
        plan: ProductionPlan,
        media_manifest: list[BeatMediaItem],
        work_dir: Path,
        output_mp4: Path,
        output_thumb: Path,
        repair_directives: list[str] | None = None,
    ) -> tuple[Path, Path, TTSResult, float]:
        work_dir.mkdir(parents=True, exist_ok=True)
        output_mp4.parent.mkdir(parents=True, exist_ok=True)

        # 1. Synthesize Voiceover & Word Timings
        tts = synthesize_narration(
            text=plan.full_script,
            output_path=work_dir / "narration",
            voice=plan.voice_name,
            target_fallback_duration=max(32.0, min(54.0, plan.target_duration_sec)),
        )

        # Target total duration tightly matched to narration + 1.1s outro breath, clamped inside 31-58s
        total_dur = max(31.5, min(58.0, tts.duration_sec + 1.1))
        if repair_directives and any("duration" in r.lower() for r in repair_directives):
            total_dur = max(33.0, min(56.0, total_dur))

        # Rescale beat timings proportionally to match actual narration duration
        raw_total = max(plan.beats[-1].end_sec, 1.0)
        scale_factor = total_dur / raw_total
        scaled_beats: list[VisualBeat] = []
        for b in plan.beats:
            sb = b.model_copy()
            sb.start_sec = round(b.start_sec * scale_factor, 3)
            sb.end_sec = round(b.end_sec * scale_factor, 3)
            scaled_beats.append(sb)
        scaled_beats[-1].end_sec = round(total_dur, 3)

        # 2. Generate Original Royalty-Free BGM & SFX Pack
        bgm_wav = generate_background_music(work_dir / "bgm.wav", duration_sec=total_dur + 1.0, mood=plan.music_mood)
        sfx_pack = generate_sfx_pack(work_dir / "sfx")

        # 3. Render Individual Styled Beats (Motion + HUD Overlays)
        trans_dur = 0.14
        beat_files: list[Path] = []
        for idx, beat in enumerate(scaled_beats):
            media = media_manifest[idx % len(media_manifest)]
            # Pad each beat slightly for xfade overlap except last beat
            pad = trans_dur if idx < len(scaled_beats) - 1 else 0.0
            clip_dur = max(1.0, (beat.end_sec - beat.start_sec) + pad)

            overlay_png = _render_hud_overlay_png(
                work_dir / f"overlay_{idx:02d}.png",
                game_name=plan.roblox_game,
                beat=beat,
                is_opening=(idx == 0),
                is_ending=(idx == len(scaled_beats) - 1),
            )
            beat_mp4 = work_dir / f"beat_{idx:02d}.mp4"
            cam_expr = _camera_filter_expr(beat.camera_motion, clip_dur)
            vf = (
                f"[0:v]trim=start={media.source_start_sec}:duration={clip_dur:.3f},setpts=PTS-STARTPTS,"
                f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,{cam_expr},"
                f"eq=contrast=1.06:saturation=1.14,fps={settings.video_fps},format=rgba[bg];"
                f"[1:v]format=rgba[ov];"
                f"[bg][ov]overlay=0:0:shortest=1,format=yuv420p[out]"
            )
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-stream_loop",
                    "-1",
                    "-i",
                    str(media.clip_path),
                    "-loop",
                    "1",
                    "-i",
                    str(overlay_png),
                    "-filter_complex",
                    vf,
                    "-map",
                    "[out]",
                    "-t",
                    f"{clip_dur:.3f}",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "19",
                    "-an",
                    str(beat_mp4),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            beat_files.append(beat_mp4)

        # 4. Chain Beats with Smooth Transitions + Progress Bar + Karaoke Subtitles
        ass_path = build_karaoke_ass(tts.word_timings, work_dir / "captions.ass")
        inputs: list[str] = []
        for bf in beat_files:
            inputs.extend(["-i", str(bf)])

        xfade_map = {
            "flash": "fadewhite",
            "wipe_up": "wipeup",
            "zoom_blur": "circleopen",
            "cut": "fade",
        }
        filter_parts: list[str] = []
        prev_label = "[0:v]"
        cumulative_dur = scaled_beats[0].end_sec - scaled_beats[0].start_sec

        for idx in range(1, len(beat_files)):
            b = scaled_beats[idx]
            tr = xfade_map.get(b.transition_in, "fade")
            out_label = f"[xf{idx}]"
            offset = max(0.2, cumulative_dur)
            filter_parts.append(
                f"{prev_label}[{idx}:v]xfade=transition={tr}:duration={trans_dur:.2f}:offset={offset:.3f}{out_label}"
            )
            prev_label = out_label
            cumulative_dur += (b.end_sec - b.start_sec)

        # Retention progress bar + karaoke ASS captions (using relative path inside cwd=work_dir)
        filter_parts.append(
            f"{prev_label}drawbox=x=0:y=1906:w='iw*min(t/{total_dur:.2f},1)':h=14:color=0xFFE600@0.95:t=fill,"
            f"ass=captions.ass,format=yuv420p[vfinal]"
        )
        video_only_mp4 = work_dir / "video_track.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                *inputs,
                "-filter_complex",
                ";".join(filter_parts),
                "-map",
                "[vfinal]",
                "-t",
                f"{total_dur:.3f}",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "20",
                "-r",
                str(settings.video_fps),
                str(video_only_mp4),
            ],
            check=True,
            cwd=str(work_dir),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # 5. Audio Mix: Narration + Sidechain-Ducked BGM + Beat-Synced SFX + Loudnorm
        # Inputs: 0=video_track.mp4 (video only), 1=narration, 2=bgm, 3..N=sfx
        sfx_inputs: list[str] = []
        sfx_filters: list[str] = []
        sfx_labels: list[str] = []
        input_idx = 3

        for b in scaled_beats:
            if b.sfx_cue != "none" and b.sfx_cue in sfx_pack:
                sfx_inputs.extend(["-i", str(sfx_pack[b.sfx_cue])])
                delay_ms = max(0, int(round(b.start_sec * 1000)))
                lbl = f"[sfx{input_idx}]"
                sfx_filters.append(f"[{input_idx}:a]adelay={delay_ms}|{delay_ms},volume=0.55{lbl}")
                sfx_labels.append(lbl)
                input_idx += 1

        # Duck BGM smoothly when narration speaks
        audio_fc = [
            "[1:a]aresample=44100,aformat=channel_layouts=stereo,apad,atrim=0:{:.3f},asplit=2[narr][narr_sc]".format(total_dur),
            "[2:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.30,atrim=0:{:.3f}[bgm]".format(total_dur),
            "[bgm][narr_sc]sidechaincompress=threshold=0.02:ratio=5:attack=25:release=260[bgm_ducked]",
        ]
        audio_fc.extend(sfx_filters)
        mix_inputs = "[narr][bgm_ducked]" + "".join(sfx_labels)
        n_mix = 2 + len(sfx_labels)

        vol_boost = "volume=1.15," if (repair_directives and any("quiet" in r.lower() for r in repair_directives)) else ""
        audio_fc.append(
            f"{mix_inputs}amix=inputs={n_mix}:duration=first:normalize=0,{vol_boost}"
            f"loudnorm=I=-14:TP=-1.0:LRA=11[aout]"
        )

        # 6. Mux Final Video + Mastered Audio
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(video_only_mp4),
                "-i",
                str(tts.audio_path),
                "-i",
                str(bgm_wav),
                *sfx_inputs,
                "-filter_complex",
                ";".join(audio_fc),
                "-map",
                "0:v",
                "-map",
                "[aout]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "48000",
                "-movflags",
                "+faststart",
                "-t",
                f"{total_dur:.3f}",
                str(output_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # 7. Extract Sharp Thumbnail Cover Frame (at 0.8s where hook banner is visible)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                "0.8",
                "-i",
                str(output_mp4),
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(output_thumb),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        return output_mp4, output_thumb, tts, total_dur
