"""Public Roblox Web & Thumbnail API client (zero-cost, no auth required for public game metadata)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx


CURATED_POPULAR_GAMES: list[dict[str, Any]] = [
    {"universe_id": "65241", "place_id": "189707", "name": "Natural Disaster Survival", "genre": "Survival", "playing": 32000},
    {"universe_id": "1686885941", "place_id": "4924922222", "name": "Brookhaven RP", "genre": "Roleplay", "playing": 410000},
    {"universe_id": "994732206", "place_id": "2753915549", "name": "Blox Fruits", "genre": "Action RPG", "playing": 380000},
    {"universe_id": "2440500124", "place_id": "6516141723", "name": "DOORS", "genre": "Horror", "playing": 45000},
    {"universe_id": "66654135", "place_id": "142823291", "name": "Murder Mystery 2", "genre": "Mystery", "playing": 95000},
    {"universe_id": "5166944221", "place_id": "15101393044", "name": "Dress To Impress", "genre": "Fashion", "playing": 160000},
    {"universe_id": "383310974", "place_id": "920587237", "name": "Adopt Me!", "genre": "Simulation", "playing": 120000},
    {"universe_id": "1359573625", "place_id": "3527629287", "name": "Tower of Hell", "genre": "Obby", "playing": 28000},
]


@dataclass
class RobloxGameSignal:
    universe_id: str
    name: str
    playing: int
    visits: int
    genre: str
    thumbnail_url: str | None = None
    thumbnail_urls: list[str] = field(default_factory=list)
    icon_url: str | None = None


def fetch_roblox_game_signals(timeout_sec: float = 10.0) -> list[RobloxGameSignal]:
    """Fetch live player counts & official thumbnails from public Roblox APIs with resilient fallback."""
    universe_ids = [g["universe_id"] for g in CURATED_POPULAR_GAMES]
    signals: list[RobloxGameSignal] = []

    try:
        with httpx.Client(timeout=timeout_sec) as client:
            games_resp = client.get(
                "https://games.roblox.com/v1/games",
                params={"universeIds": ",".join(universe_ids)},
            )
            thumb_resp = client.get(
                "https://thumbnails.roblox.com/v1/games/multiget/thumbnails",
                params={
                    "universeIds": ",".join(universe_ids),
                    "countPerUniverse": 5,
                    "size": "768x432",
                    "format": "Png",
                    "isCircular": "false",
                },
            )
            icon_resp = client.get(
                "https://thumbnails.roblox.com/v1/games/icons",
                params={
                    "universeIds": ",".join(universe_ids),
                    "size": "512x512",
                    "format": "Png",
                    "isCircular": "false",
                },
            )

            thumb_map: dict[str, list[str]] = {}
            if thumb_resp.status_code == 200:
                for item in thumb_resp.json().get("data", []):
                    uid = str(item.get("universeId", ""))
                    thumbs = [t["imageUrl"] for t in item.get("thumbnails", []) if t.get("imageUrl")]
                    if uid and thumbs:
                        thumb_map[uid] = thumbs

            icon_map: dict[str, str] = {}
            if icon_resp.status_code == 200:
                for item in icon_resp.json().get("data", []):
                    uid = str(item.get("targetId", ""))
                    if uid and item.get("imageUrl"):
                        icon_map[uid] = item["imageUrl"]

            if games_resp.status_code == 200:
                for g in games_resp.json().get("data", []):
                    uid = str(g.get("id", ""))
                    urls = thumb_map.get(uid, [])
                    signals.append(
                        RobloxGameSignal(
                            universe_id=uid,
                            name=g.get("name", "Roblox Experience"),
                            playing=int(g.get("playing", 0)),
                            visits=int(g.get("visits", 0)),
                            genre=g.get("genre", "Adventure") or "Adventure",
                            thumbnail_url=urls[0] if urls else None,
                            thumbnail_urls=urls,
                            icon_url=icon_map.get(uid),
                        )
                    )
    except Exception:
        signals = []

    if not signals:
        signals = [
            RobloxGameSignal(
                universe_id=g["universe_id"],
                name=g["name"],
                playing=g["playing"],
                visits=g["playing"] * 1000,
                genre=g["genre"],
            )
            for g in CURATED_POPULAR_GAMES
        ]

    signals.sort(key=lambda s: s.playing, reverse=True)
    return signals


def download_asset_image(url: str | None, dest_path: Path, timeout_sec: float = 10.0) -> bool:
    """Download an official Roblox thumbnail/icon image if URL is available."""
    if not url:
        return False
    try:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        with httpx.Client(timeout=timeout_sec, follow_redirects=True) as client:
            resp = client.get(url)
            if resp.status_code == 200 and len(resp.content) > 1024:
                dest_path.write_bytes(resp.content)
                return True
    except Exception:
        return False
    return False
