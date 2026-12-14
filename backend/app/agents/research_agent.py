"""AGENT A: Research Agent — Roblox trends, viral meme formats, hooks, and anti-duplication."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import ShortVideo, TrendResearch, VideoConcept
from app.services.llm_client import FreeLLMRouter
from app.services.roblox_api import fetch_roblox_game_signals


MEME_FORMAT_PLAYBOOK = [
    {
        "format": "0.1s Clutch Twist",
        "pacing_sec": 1.8,
        "hook_pattern": "Never trust {game} at 1 HP...",
        "retention_mechanic": "Countdown tension + sudden reversal + loopable ending",
    },
    {
        "format": "Secret Mechanic Mythbust",
        "pacing_sec": 2.1,
        "hook_pattern": "99% of {game} players walk right past THIS...",
        "retention_mechanic": "Visual curiosity gap + step-by-step payoff + bonus secret",
    },
    {
        "format": "Noob vs Pro Escalation",
        "pacing_sec": 1.7,
        "hook_pattern": "Day 1 vs Day 1000 in {game} looks illegal...",
        "retention_mechanic": "Rapid 3-tier contrast cuts synced to beat drops",
    },
    {
        "format": "Unspoken Server Rule",
        "pacing_sec": 2.0,
        "hook_pattern": "If someone does THIS in {game}, leave the server...",
        "retention_mechanic": "Relatable player psychology + comedic escalation",
    },
    {
        "format": "Physics Glitch Chain Reaction",
        "pacing_sec": 1.6,
        "hook_pattern": "One wrong jump broke the entire {game} lobby...",
        "retention_mechanic": "Cause-and-effect dominoes + screen-shake punch-in",
    },
]


class ResearchAgent:
    """Researches live Roblox popularity signals and past channel wins without copying creators."""

    def __init__(self, db: Session, llm: FreeLLMRouter) -> None:
        self.db = db
        self.llm = llm

    def run(self, analytics_insights: dict[str, Any] | None = None) -> TrendResearch:
        signals = fetch_roblox_game_signals()
        recent_titles = [
            c.title for c in self.db.query(VideoConcept).order_by(VideoConcept.id.desc()).limit(15).all()
        ]
        recent_games = [
            c.roblox_game for c in self.db.query(VideoConcept).order_by(VideoConcept.id.desc()).limit(6).all()
        ]

        games_payload = [
            {
                "universe_id": s.universe_id,
                "name": s.name,
                "playing": s.playing,
                "genre": s.genre,
                "thumbnail_url": s.thumbnail_url,
                "icon_url": s.icon_url,
            }
            for s in signals[:8]
        ]

        system_prompt = (
            "You are Agent A (Roblox Shorts Research Strategist) targeting US viewers. "
            "Analyze trending Roblox games, fast-paced meme storytelling patterns, and opening hooks. "
            "NEVER copy existing creators' videos. Return strict JSON with keys: "
            "meme_formats (list of strings), hook_patterns (list of strings), "
            "opportunities (list of objects with game, universe_id, angle, why_it_works), summary (string)."
        )
        user_prompt = (
            f"Live top Roblox games: {games_payload[:6]}\n"
            f"Recent games we already covered (diversify away from repeating back-to-back): {recent_games}\n"
            f"Recent titles to avoid repeating: {recent_titles[:8]}\n"
            f"Analytics insights: {analytics_insights or {}}\n"
            "Identify 5 fresh original Roblox Shorts opportunities under 60s."
        )

        llm_data, provider = self.llm.generate_json(system_prompt, user_prompt)

        if llm_data and isinstance(llm_data.get("opportunities"), list) and llm_data["opportunities"]:
            meme_formats = llm_data.get("meme_formats", [m["format"] for m in MEME_FORMAT_PLAYBOOK])
            hook_patterns = llm_data.get("hook_patterns", [m["hook_pattern"] for m in MEME_FORMAT_PLAYBOOK])
            opportunities = llm_data["opportunities"]
            raw_summary = str(llm_data.get("summary", "Live Roblox trend synthesis completed."))
        else:
            # Deterministic zero-cost fallback grounded in live Roblox player counts
            # Rotate games that haven't been used in the very last 2 runs
            fresh_signals = [s for s in signals if s.name not in recent_games[:2]] or signals
            opportunities = []
            for idx, sig in enumerate(fresh_signals[:5]):
                fmt = MEME_FORMAT_PLAYBOOK[idx % len(MEME_FORMAT_PLAYBOOK)]
                opportunities.append(
                    {
                        "game": sig.name,
                        "universe_id": sig.universe_id,
                        "angle": f"{fmt['format']} in {sig.name}",
                        "hook_template": fmt["hook_pattern"].format(game=sig.name),
                        "why_it_works": f"{sig.playing:,} active players; {fmt['retention_mechanic']}",
                        "format": fmt["format"],
                    }
                )
            meme_formats = [m["format"] for m in MEME_FORMAT_PLAYBOOK]
            hook_patterns = [m["hook_pattern"] for m in MEME_FORMAT_PLAYBOOK]
            raw_summary = (
                f"Synthesized {len(opportunities)} original Roblox Shorts opportunities across "
                f"{', '.join(s.name for s in fresh_signals[:4])} using live player activity."
            )

        research = TrendResearch(
            run_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            niche="roblox_shorts",
            trending_games=games_payload,
            meme_formats=meme_formats,
            hook_patterns=hook_patterns,
            opportunities=opportunities,
            raw_summary=raw_summary,
            provider_used=provider,
        )
        self.db.add(research)
        self.db.commit()
        self.db.refresh(research)
        return research
