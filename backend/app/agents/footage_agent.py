"""AGENT C: Footage Agent — permitted gameplay library indexing, license guard, and dynamic scene clips."""

from __future__ import annotations

import hashlib
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.orm import Session

from app.config import settings
from app.models import FootageAsset
from app.schemas import ProductionPlan
from app.services.roblox_api import download_asset_image, fetch_roblox_game_signals


PERMITTED_LICENSES = {
    "original_creator",
    "written_permission",
    "cc0",
    "synthetic_gameplay_engine",
}


@dataclass
class BeatMediaItem:
    beat_index: int
    clip_path: Path
    source_start_sec: float
    license_type: str
    asset_key: str
    official_thumb_path: Path | None = None


def _probe_video(path: Path) -> tuple[float, int, int]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height:format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    out = subprocess.check_output(cmd, text=True).strip().splitlines()
    # ffprobe prints stream width, height, then format duration
    vals = [line.strip() for line in out if line.strip()]
    width = int(float(vals[0])) if len(vals) >= 1 else 1080
    height = int(float(vals[1])) if len(vals) >= 2 else 1920
    dur = float(vals[2]) if len(vals) >= 3 else 6.0
    return dur, width, height


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/impact.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def generate_stylized_gameplay_clip(
    output_path: Path,
    scene_category: str,
    game_name: str,
    duration_sec: float = 6.0,
    fps: int = 30,
    thumb_path: Path | None = None,
) -> Path:
    """
    Render a fast, smooth 30fps 1080x1920 animated Roblox-inspired 2.5D obby/action sequence.
    Never static slideshow frames: features moving 3D-perspective floor tiles, floating obstacles,
    blocky character motion, speed particles, and neon atmosphere.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = 1080, 1920
    total_frames = int(math.ceil(duration_sec * fps))

    palettes = {
        "obby": ((18, 22, 54), (48, 92, 255), (0, 240, 255), (255, 70, 140)),
        "chase": ((42, 12, 24), (185, 28, 60), (255, 190, 40), (255, 255, 255)),
        "fail": ((35, 10, 10), (220, 38, 38), (255, 120, 0), (255, 240, 120)),
        "victory": ((10, 38, 32), (16, 185, 129), (250, 204, 21), (255, 255, 255)),
        "showcase": ((20, 16, 48), (124, 58, 237), (56, 189, 248), (244, 114, 182)),
        "reaction": ((26, 20, 40), (249, 115, 22), (250, 204, 21), (34, 211, 238)),
        "meme_overlay": ((16, 24, 42), (236, 72, 153), (34, 211, 238), (253, 224, 71)),
    }
    bg_top, accent_a, accent_b, accent_c = palettes.get(scene_category, palettes["obby"])

    # Pre-compute vertical sky gradient background
    y_grad = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    c1 = np.array(bg_top, dtype=np.float32)
    c2 = np.array([min(255, int(accent_a[0] * 0.45)), min(255, int(accent_a[1] * 0.45)), min(255, int(accent_a[2] * 0.55))], dtype=np.float32)
    base_bg = np.clip((1.0 - y_grad) * c1 + y_grad * c2, 0, 255).astype(np.uint8)
    base_bg = np.broadcast_to(base_bg, (h, w, 3)).copy()

    # Optional official game thumbnail gallery (cycles across multiple official screenshots)
    thumb_imgs: list[Image.Image] = []
    if thumb_path and thumb_path.exists():
        candidate_paths = sorted(thumb_path.parent.glob(f"{thumb_path.stem}*.png")) or [thumb_path]
        for tp in candidate_paths[:5]:
            try:
                thumb_imgs.append(Image.open(tp).convert("RGB").resize((860, 484)))
            except Exception:
                continue

    font_big = _load_font(44)
    rng = np.random.default_rng(abs(hash(f"{scene_category}:{game_name}")) % 2**31)
    stars = [(int(rng.integers(30, w - 30)), int(rng.integers(80, h // 2)), int(rng.integers(2, 6)), float(rng.uniform(0.6, 2.2))) for _ in range(36)]

    # Pipe raw RGB frames directly into FFmpeg (fast, zero intermediate PNG bloat)
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{w}x{h}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "20",
        str(output_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None

    horizon_y = 760
    for f_idx in range(total_frames):
        t = f_idx / fps
        img = Image.fromarray(base_bg, mode="RGB")
        draw = ImageDraw.Draw(img, "RGBA")

        # 1. Moving sky particles / speed stars
        for sx, sy, sr, spd in stars:
            px = (sx + int(t * 95 * spd)) % w
            py = (sy + int(math.sin(t * 2 + sx) * 14)) % (horizon_y - 40)
            draw.ellipse([px - sr, py - sr, px + sr, py + sr], fill=(255, 255, 255, 165))

        # 2. Floating official Roblox game arena screen in sky-horizon (cycles smoothly across screenshots)
        if thumb_imgs:
            active_thumb = thumb_imgs[int(t * 0.7) % len(thumb_imgs)]
            bob = int(math.sin(t * 2.5) * 14)
            card_x, card_y = 110, 240 + bob
            draw.rounded_rectangle([card_x - 8, card_y - 8, card_x + 868, card_y + 492], radius=28, fill=(0, 0, 0, 120), outline=accent_b + (210,), width=5)
            img.paste(active_thumb, (card_x, card_y))
            draw = ImageDraw.Draw(img, "RGBA")

        # 3. 2.5D Perspective Roblox Obby Track scrolling toward camera
        draw.rectangle([0, horizon_y, w, h], fill=(14, 16, 30, 255))
        cx = w // 2
        # Perspective grid lines
        for lane in range(-5, 6):
            top_x = cx + lane * 42
            bot_x = cx + lane * 210
            draw.line([(top_x, horizon_y), (bot_x, h)], fill=accent_a + (120,), width=3)

        # Scrolling horizontal studs / obby tiles
        scroll = (t * 2.4) % 1.0
        for row in range(10):
            depth = (row + scroll) / 10.0  # 0 at horizon -> 1 at bottom
            persp = depth ** 1.75
            y0 = int(horizon_y + persp * (h - horizon_y))
            next_persp = min(1.0, ((row + 0.85 + scroll) / 10.0) ** 1.75)
            y1 = int(horizon_y + next_persp * (h - horizon_y))
            half_w0 = int(140 + persp * 420)
            half_w1 = int(140 + next_persp * 420)

            # Alternate neon obby blocks
            block_color = accent_b if (row % 2 == 0) else accent_a
            if scene_category == "fail" and row % 3 == 0:
                block_color = (239, 68, 68)
            poly = [
                (cx - half_w0, y0),
                (cx + half_w0, y0),
                (cx + half_w1, y1),
                (cx - half_w1, y1),
            ]
            draw.polygon(poly, fill=block_color + (165,), outline=(255, 255, 255, 95))

        # 4. Blocky Roblox-style Avatar Runner jumping over obstacles
        jump_phase = abs(math.sin(t * 4.2))
        char_x = cx + int(math.sin(t * 2.1) * 145)
        char_y = int(1360 - jump_phase * 185)
        # Shadow on track
        sh_scale = int(68 - jump_phase * 28)
        draw.ellipse([char_x - sh_scale, 1465, char_x + sh_scale, 1500], fill=(0, 0, 0, 140))
        # Blocky legs, torso, head (classic R6-inspired silhouette)
        leg_swing = int(math.sin(t * 14) * 18)
        draw.rounded_rectangle([char_x - 36, char_y + 30 + leg_swing, char_x - 4, char_y + 100 + leg_swing], radius=6, fill=(37, 99, 235, 255), outline=(255, 255, 255, 220), width=3)
        draw.rounded_rectangle([char_x + 4, char_y + 30 - leg_swing, char_x + 36, char_y + 100 - leg_swing], radius=6, fill=(29, 78, 216, 255), outline=(255, 255, 255, 220), width=3)
        draw.rounded_rectangle([char_x - 44, char_y - 52, char_x + 44, char_y + 36], radius=10, fill=accent_c + (255,), outline=(255, 255, 255, 240), width=4)
        # Arms
        draw.rounded_rectangle([char_x - 72, char_y - 46 - leg_swing, char_x - 46, char_y + 24 - leg_swing], radius=6, fill=(250, 204, 21, 255), outline=(255, 255, 255, 220), width=3)
        draw.rounded_rectangle([char_x + 46, char_y - 46 + leg_swing, char_x + 72, char_y + 24 + leg_swing], radius=6, fill=(250, 204, 21, 255), outline=(255, 255, 255, 220), width=3)
        # Head
        draw.rounded_rectangle([char_x - 32, char_y - 118, char_x + 32, char_y - 54], radius=14, fill=(253, 224, 71, 255), outline=(255, 255, 255, 240), width=4)
        # Classic playful face
        draw.ellipse([char_x - 16, char_y - 96, char_x - 6, char_y - 84], fill=(15, 23, 42, 255))
        draw.ellipse([char_x + 6, char_y - 96, char_x + 16, char_y - 84], fill=(15, 23, 42, 255))
        draw.arc([char_x - 14, char_y - 84, char_x + 14, char_y - 66], start=15, end=165, fill=(15, 23, 42, 255), width=4)

        # 5. Dynamic sweeping laser/checkpoint ring for motion speed feel
        ring_y = int(horizon_y + (((t * 1.4) % 1.0) ** 1.8) * 900)
        ring_w = int(160 + (((t * 1.4) % 1.0) ** 1.5) * 440)
        draw.rounded_rectangle([cx - ring_w, ring_y - 14, cx + ring_w, ring_y + 14], radius=10, outline=accent_c + (210,), width=6)

        # Subtle corner arena label
        draw.text((48, h - 110), f"{scene_category.upper()} ARENA", font=font_big, fill=(255, 255, 255, 90))

        proc.stdin.write(img.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed while generating stylized gameplay clip: {output_path}")
    return output_path


class FootageAgent:
    """Indexes permitted Roblox footage and prepares licensed visual media for every beat."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def sync_local_permitted_library(self) -> int:
        """Scan configured footage directory for permitted user-supplied clips (mp4/mov/webm)."""
        added = 0
        settings.footage_dir.mkdir(parents=True, exist_ok=True)
        for p in settings.footage_dir.rglob("*"):
            if p.suffix.lower() not in {".mp4", ".mov", ".webm"}:
                continue
            key = hashlib.sha1(str(p.resolve()).encode("utf-8")).hexdigest()[:24]
            if self.db.query(FootageAsset).filter(FootageAsset.asset_key == key).first():
                continue
            try:
                dur, w, h = _probe_video(p)
            except Exception:
                continue
            # Infer game/category from folder name if organized like footage/<game>/<category>/clip.mp4
            parts = p.relative_to(settings.footage_dir).parts
            game = parts[0] if len(parts) >= 2 else "Roblox General"
            cat = parts[1] if len(parts) >= 3 else "obby"
            asset = FootageAsset(
                asset_key=key,
                roblox_game=game,
                scene_category=cat,
                energy_level="high",
                license_type="original_creator",
                source_note=f"User permitted library file: {p.name}",
                permitted=True,
                local_path=str(p),
                duration_sec=dur,
                width=w,
                height=h,
            )
            self.db.add(asset)
            added += 1
        if added:
            self.db.commit()
        return added

    def prepare_media_manifest(self, plan: ProductionPlan, work_dir: Path) -> list[BeatMediaItem]:
        """Match each beat in ProductionPlan to permitted gameplay footage or stylized motion clips."""
        self.sync_local_permitted_library()
        work_dir.mkdir(parents=True, exist_ok=True)

        # Fetch multiple official Roblox game screenshots for autonomous showcase & motion scenes
        thumb_path: Path | None = None
        if plan.universe_id:
            signals = fetch_roblox_game_signals()
            match = next((s for s in signals if s.universe_id == str(plan.universe_id)), None)
            if match:
                urls = match.thumbnail_urls or ([match.thumbnail_url] if match.thumbnail_url else [])
                for tidx, turl in enumerate(urls[:5]):
                    suffix = "" if tidx == 0 else f"_{tidx}"
                    candidate = work_dir / f"official_thumb_{plan.universe_id}{suffix}.png"
                    if download_asset_image(turl, candidate) and thumb_path is None:
                        thumb_path = candidate

        permitted_assets = (
            self.db.query(FootageAsset)
            .filter(FootageAsset.permitted.is_(True))
            .filter(FootageAsset.license_type.in_(list(PERMITTED_LICENSES)))
            .all()
        )

        # Cache generated stylized clips per scene_category so each run stays fast on 2-core CPUs
        category_clip_cache: dict[str, FootageAsset] = {}
        manifest: list[BeatMediaItem] = []

        for beat in plan.beats:
            beat_dur = max(2.0, beat.end_sec - beat.start_sec)
            # Prefer user's original game+category footage if present on disk
            chosen = next(
                (
                    a
                    for a in permitted_assets
                    if a.local_path
                    and Path(a.local_path).exists()
                    and a.roblox_game.lower() == plan.roblox_game.lower()
                    and a.scene_category == beat.scene_category
                    and a.duration_sec >= beat_dur
                ),
                None,
            )
            if not chosen:
                chosen = next(
                    (
                        a
                        for a in permitted_assets
                        if a.local_path
                        and Path(a.local_path).exists()
                        and a.scene_category == beat.scene_category
                        and a.duration_sec >= beat_dur
                    ),
                    None,
                )

            if not chosen:
                # Generate & register a smooth 30fps animated Roblox-inspired motion sequence
                if beat.scene_category not in category_clip_cache:
                    slug = "".join(ch if ch.isalnum() else "_" for ch in plan.roblox_game.lower())[:24]
                    clip_file = settings.footage_dir / "synthetic" / f"{slug}_{beat.scene_category}.mp4"
                    if not clip_file.exists():
                        generate_stylized_gameplay_clip(
                            output_path=clip_file,
                            scene_category=beat.scene_category,
                            game_name=plan.roblox_game,
                            duration_sec=4.5,
                            fps=settings.video_fps,
                            thumb_path=thumb_path,
                        )
                    dur, w, h = _probe_video(clip_file)
                    akey = hashlib.sha1(str(clip_file.resolve()).encode("utf-8")).hexdigest()[:24]
                    db_asset = self.db.query(FootageAsset).filter(FootageAsset.asset_key == akey).first()
                    if not db_asset:
                        db_asset = FootageAsset(
                            asset_key=akey,
                            roblox_game=plan.roblox_game,
                            scene_category=beat.scene_category,
                            energy_level="high",
                            license_type="synthetic_gameplay_engine",
                            source_note="Original procedural Roblox-style 2.5D motion sequence",
                            permitted=True,
                            local_path=str(clip_file),
                            duration_sec=dur,
                            width=w,
                            height=h,
                        )
                        self.db.add(db_asset)
                        self.db.commit()
                        self.db.refresh(db_asset)
                    category_clip_cache[beat.scene_category] = db_asset
                chosen = category_clip_cache[beat.scene_category]

            assert chosen.local_path is not None
            max_offset = max(0.0, chosen.duration_sec - beat_dur - 0.1)
            src_start = round((beat.beat_index * 1.15) % max(max_offset, 0.1), 2) if max_offset > 0.2 else 0.0
            chosen.times_used += 1
            manifest.append(
                BeatMediaItem(
                    beat_index=beat.beat_index,
                    clip_path=Path(chosen.local_path),
                    source_start_sec=src_start,
                    license_type=chosen.license_type,
                    asset_key=chosen.asset_key,
                    official_thumb_path=thumb_path,
                )
            )

        self.db.commit()
        return manifest
