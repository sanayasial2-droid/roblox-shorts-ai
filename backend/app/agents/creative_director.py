"""AGENT B: Creative Director — original concept scoring, scripts, hooks, and scene-by-scene editing plans."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from sqlalchemy.orm import Session

from app.models import TrendResearch, VideoConcept
from app.schemas import ProductionPlan, VisualBeat
from app.services.llm_client import FreeLLMRouter


def _similarity_hash(text: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
    tokens = sorted(set(normalized.split()))
    return hashlib.sha256(" ".join(tokens).encode("utf-8")).hexdigest()[:32]


def _jaccard_similarity(a: str, b: str) -> float:
    sa = set(re.sub(r"[^a-z0-9]+", " ", a.lower()).split())
    sb = set(re.sub(r"[^a-z0-9]+", " ", b.lower()).split())
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


class CreativeDirector:
    """Generates, scores, deduplicates, and scripts original Shorts with tight editing plans."""

    def __init__(self, db: Session, llm: FreeLLMRouter) -> None:
        self.db = db
        self.llm = llm

    def generate_and_select_concepts(
        self,
        research: TrendResearch,
        target_count: int = 2,
        analytics_insights: dict[str, Any] | None = None,
    ) -> list[VideoConcept]:
        existing_concepts = self.db.query(VideoConcept).order_by(VideoConcept.id.desc()).limit(40).all()
        existing_hashes = {c.similarity_hash for c in existing_concepts}
        existing_titles = [c.title for c in existing_concepts]

        system_prompt = (
            "You are Agent B (Creative Director for US Roblox YouTube Shorts). "
            "Generate 5 wildly entertaining, original 34-44 second Shorts concepts. "
            "Each concept must have: an instant curiosity/shock hook in the first 1.8s, "
            "escalating humor or tension, a surprising twist, and a seamless loopable ending. "
            "Return strict JSON: {\"concepts\": [{\"title\": str, \"roblox_game\": str, "
            "\"universe_id\": str, \"format_archetype\": str, \"hook_text\": str, "
            "\"premise\": str, \"loop_ending\": str, \"originality_score\": number, "
            "\"entertainment_score\": number}]}"
        )
        user_prompt = (
            f"Opportunities: {research.opportunities[:5]}\n"
            f"Recent titles to avoid duplicating: {existing_titles[:12]}\n"
            f"Winning analytics patterns: {analytics_insights or {}}\n"
            "Score each 0-100 on originality_score and entertainment_score."
        )

        llm_data, _ = self.llm.generate_json(system_prompt, user_prompt)
        raw_concepts = llm_data.get("concepts", []) if llm_data else []

        if not raw_concepts:
            raw_concepts = self._deterministic_concepts(research)

        scored_models: list[VideoConcept] = []
        for item in raw_concepts:
            title = str(item.get("title", "Roblox Secret Twist")).strip()[:150]
            game = str(item.get("roblox_game", "Natural Disaster Survival")).strip()[:110]
            hook = str(item.get("hook_text", "Wait until the last second...")).strip()[:220]
            premise = str(item.get("premise", "")).strip()
            loop_ending = str(item.get("loop_ending", "And that is exactly why...")).strip()

            sig = _similarity_hash(f"{title} {game} {hook}")
            too_similar = sig in existing_hashes or any(
                _jaccard_similarity(title, prev) > 0.65 for prev in existing_titles
            )

            orig = float(item.get("originality_score", 82.0))
            ent = float(item.get("entertainment_score", 84.0))
            total = round((orig * 0.45 + ent * 0.55), 2)

            concept = VideoConcept(
                research_id=research.id,
                title=title,
                roblox_game=game,
                universe_id=str(item.get("universe_id", "")) or None,
                format_archetype=str(item.get("format_archetype", "0.1s Clutch Twist"))[:60],
                hook_text=hook,
                premise=premise,
                loop_ending=loop_ending,
                originality_score=orig,
                entertainment_score=ent,
                total_score=total,
                similarity_hash=sig,
                selected=False,
                status="rejected" if too_similar else "proposed",
                rejection_reason="Too similar to recent channel concept" if too_similar else None,
            )
            self.db.add(concept)
            if not too_similar:
                scored_models.append(concept)
                existing_hashes.add(sig)
                existing_titles.append(title)

        self.db.commit()

        # Select top `target_count` concepts clearing quality floor (>= 72)
        eligible = sorted(
            [c for c in scored_models if c.total_score >= 72.0],
            key=lambda c: c.total_score,
            reverse=True,
        )
        selected: list[VideoConcept] = []
        used_games: set[str] = set()
        for c in eligible:
            # Prefer distinct games across the 2 daily Shorts when possible
            if len(selected) < target_count and (c.roblox_game not in used_games or len(eligible) <= target_count):
                c.selected = True
                c.status = "selected"
                selected.append(c)
                used_games.add(c.roblox_game)
        self.db.commit()
        for c in selected:
            self.db.refresh(c)
        return selected

    def build_production_plan(self, concept: VideoConcept) -> ProductionPlan:
        """Create a complete, tightly timed scene-by-scene ProductionPlan (32-45s)."""
        system_prompt = (
            "You are Agent B designing a frame-accurate editing plan for a 9:16 Roblox YouTube Short (34-42 seconds). "
            "Break the story into 9-11 fast-paced VisualBeat objects (1.8-4.5s each) with energetic US narration, "
            "camera_motion (punch_in|zoom_out|ken_burns|shake|whip_pan|static_pop), "
            "scene_category (obby|chase|reaction|fail|victory|showcase|meme_overlay), "
            "transition_in (cut|flash|zoom_blur|wipe_up), sfx_cue (none|whoosh|pop|boom|chime|riser|glitch), "
            "hud_badge (short 2-4 word HUD label), and optional chat_bubble. "
            "The final beat narration must loop naturally back into Beat 0's hook. "
            "Return strict JSON matching: {title_seed, music_mood, voice_name, hashtags, beats: [...]}"
        )
        user_prompt = (
            f"Title: {concept.title}\n"
            f"Roblox Game: {concept.roblox_game}\n"
            f"Format: {concept.format_archetype}\n"
            f"Hook: {concept.hook_text}\n"
            f"Premise: {concept.premise}\n"
            f"Loop ending: {concept.loop_ending}\n"
            "Keep total narration around 80-105 spoken words (~34-42s at natural fast US Shorts pace)."
        )

        llm_data, _ = self.llm.generate_json(system_prompt, user_prompt)
        if llm_data and isinstance(llm_data.get("beats"), list) and len(llm_data["beats"]) >= 6:
            try:
                beats = self._normalize_beats(llm_data["beats"])
                full_script = " ".join(b.narration for b in beats)
                total_dur = max(32.0, min(58.0, beats[-1].end_sec))
                mood = llm_data.get("music_mood", "hype_arcade")
                if mood not in {"hype_arcade", "mystery_synth", "chaos_meme", "victory_chill"}:
                    mood = "hype_arcade"
                return ProductionPlan(
                    title_seed=str(llm_data.get("title_seed", concept.title))[:90],
                    roblox_game=concept.roblox_game,
                    universe_id=concept.universe_id,
                    format_archetype=concept.format_archetype,
                    hook_text=concept.hook_text,
                    full_script=full_script,
                    loop_ending=concept.loop_ending,
                    music_mood=mood,
                    voice_name=str(llm_data.get("voice_name", "en-US-AndrewNeural")),
                    target_duration_sec=total_dur,
                    beats=beats,
                    hashtags=llm_data.get("hashtags", ["#Roblox", "#RobloxShorts", "#Gaming", "#Shorts"]),
                    contains_synthetic_media=True,
                )
            except Exception:
                pass

        return self._deterministic_production_plan(concept)

    def _normalize_beats(self, raw_beats: list[dict[str, Any]]) -> list[VisualBeat]:
        valid_cats = {"obby", "chase", "reaction", "fail", "victory", "showcase", "meme_overlay"}
        valid_cams = {"punch_in", "zoom_out", "ken_burns", "shake", "whip_pan", "static_pop"}
        valid_trans = {"cut", "flash", "zoom_blur", "wipe_up"}
        valid_sfx = {"none", "whoosh", "pop", "boom", "chime", "riser", "glitch"}

        beats: list[VisualBeat] = []
        cursor = 0.0
        for idx, rb in enumerate(raw_beats[:12]):
            dur = float(rb.get("end_sec", cursor + 3.5)) - float(rb.get("start_sec", cursor))
            dur = max(2.2, min(5.5, dur))
            cat = rb.get("scene_category", "obby")
            cam = rb.get("camera_motion", "punch_in")
            trn = rb.get("transition_in", "cut")
            sfx = rb.get("sfx_cue", "pop")
            beats.append(
                VisualBeat(
                    beat_index=idx,
                    start_sec=round(cursor, 2),
                    end_sec=round(cursor + dur, 2),
                    narration=str(rb.get("narration", "")).strip() or "Watch what happens next!",
                    on_screen_hook=str(rb.get("on_screen_hook", ""))[:48],
                    scene_category=cat if cat in valid_cats else "obby",
                    camera_motion=cam if cam in valid_cams else "punch_in",
                    transition_in=trn if trn in valid_trans else "cut",
                    sfx_cue=sfx if sfx in valid_sfx else "pop",
                    hud_badge=str(rb.get("hud_badge", ""))[:28],
                    chat_bubble=str(rb.get("chat_bubble", ""))[:52],
                )
            )
            cursor += dur

        # Guarantee 32-55s runtime window
        if cursor < 32.0 and beats:
            extra = (33.5 - cursor) / len(beats)
            new_cursor = 0.0
            for b in beats:
                d = (b.end_sec - b.start_sec) + extra
                b.start_sec = round(new_cursor, 2)
                b.end_sec = round(new_cursor + d, 2)
                new_cursor += d
        return beats

    def _deterministic_concepts(self, research: TrendResearch) -> list[dict[str, Any]]:
        games = research.trending_games or [{"name": "Natural Disaster Survival", "universe_id": "65241"}]
        templates = [
            {
                "title": "The 0.1 Second Jump Trick Nobody Uses in {game}",
                "format_archetype": "0.1s Clutch Twist",
                "hook_text": "Wait—if you jump at 0.1 seconds in {game}, the whole physics engine breaks!",
                "premise": "A player looks completely doomed on the final obstacle, triggers an obscure corner-clip timing, and steals first place from a toxic lobby.",
                "loop_ending": "Which is why you should always remember...",
                "originality_score": 87.0,
                "entertainment_score": 90.0,
            },
            {
                "title": "Why Every {game} Lobby Stops Talking When This Spawns",
                "format_archetype": "Unspoken Server Rule",
                "hook_text": "The moment you see THIS spawn in {game}, do not move a single stud.",
                "premise": "Explains an escalating chain reaction in public servers where greedy players rush the spawn and get launched off the map while one patient noob sweeps the win.",
                "loop_ending": "And right as the round resets, you realize...",
                "originality_score": 85.0,
                "entertainment_score": 88.0,
            },
            {
                "title": "Day 1 Noob vs Day 1000 Speedrunner in {game}",
                "format_archetype": "Noob vs Pro Escalation",
                "hook_text": "Day 1 players spend ten minutes here—Day 1000 players clear it in three frames.",
                "premise": "Rapid side-by-side escalation from clueless beginner mistakes to absurd pro movement tech with a hilarious karma plot twist at the finish line.",
                "loop_ending": "Still, even pros forget the number one rule:",
                "originality_score": 83.0,
                "entertainment_score": 86.0,
            },
            {
                "title": "I Tested the Secret Room Rumor in {game}",
                "format_archetype": "Secret Mechanic Mythbust",
                "hook_text": "Everyone thinks this wall in {game} is solid—until you emote sideways.",
                "premise": "Mythbusts an alleged hidden room, shows the exact setup fail twice, then nails the clip into a secret developer easter egg room.",
                "loop_ending": "Now you know what happens when you test...",
                "originality_score": 86.0,
                "entertainment_score": 87.0,
            },
        ]
        results: list[dict[str, Any]] = []
        for idx, tpl in enumerate(templates):
            g = games[idx % len(games)]
            gname = g.get("name", "Roblox Obby")
            results.append(
                {
                    "title": tpl["title"].format(game=gname),
                    "roblox_game": gname,
                    "universe_id": str(g.get("universe_id", "")),
                    "format_archetype": tpl["format_archetype"],
                    "hook_text": tpl["hook_text"].format(game=gname),
                    "premise": tpl["premise"],
                    "loop_ending": tpl["loop_ending"],
                    "originality_score": tpl["originality_score"],
                    "entertainment_score": tpl["entertainment_score"],
                }
            )
        return results

    def _deterministic_production_plan(self, concept: VideoConcept) -> ProductionPlan:
        g = concept.roblox_game
        raw_beats = [
            (0.0, 3.4, f"{concept.hook_text}", "WAIT FOR IT...", "showcase", "zoom_out", "flash", "boom", "0.1S TRICK", ""),
            (3.4, 7.2, f"Most {g} players panic the second the floor starts disappearing beneath their avatar.", "EVERY LOBBY BE LIKE:", "obby", "punch_in", "cut", "whoosh", "PANIC MODE", "[Player1]: WE'RE COOKED"),
            (7.2, 11.4, "They sprint straight for the highest tower, thinking height keeps them safe.", "", "chase", "ken_burns", "wipe_up", "pop", "ROOKIE MOVE", ""),
            (11.4, 15.6, "Big mistake. That tower turns into a giant domino trap in five seconds flat.", "BIG MISTAKE", "fail", "shake", "flash", "glitch", "TRAP TRIGGERED", "[System]: +10 CHAOS"),
            (15.6, 19.8, "Watch what happens instead when you hug the outer corner barrier right before the countdown hits zero.", "WATCH THE CORNER", "obby", "punch_in", "zoom_blur", "riser", "SECRET ANGLE", ""),
            (19.8, 24.2, "Right as the hitbox refreshes, tap jump once—not twice—and your momentum slingshots forward.", "", "meme_overlay", "whip_pan", "cut", "pop", "1-TAP BOOST", "[Pro]: NO WAY?!"),
            (24.2, 28.6, "Suddenly you skip half the map while everyone else is still arguing in chat.", "SKIPPED 50%!", "victory", "zoom_out", "flash", "chime", "STAGE SKIPPED", "[Chat]: HACKER?!"),
            (28.6, 33.0, "Zero exploits, pure engine timing—and the best part is the finish pad gives double points for speed.", "", "reaction", "ken_burns", "cut", "pop", "2X REWARD", ""),
            (33.0, 36.8, f"{concept.loop_ending} never trust {g} at one HP without checking the corner.", "LOOP IT AGAIN", "victory", "punch_in", "wipe_up", "whoosh", "GG +1 WIN", ""),
        ]
        beats = [
            VisualBeat(
                beat_index=i,
                start_sec=b[0],
                end_sec=b[1],
                narration=b[2],
                on_screen_hook=b[3],
                scene_category=b[4],  # type: ignore[arg-type]
                camera_motion=b[5],   # type: ignore[arg-type]
                transition_in=b[6],   # type: ignore[arg-type]
                sfx_cue=b[7],         # type: ignore[arg-type]
                hud_badge=b[8],
                chat_bubble=b[9],
            )
            for i, b in enumerate(raw_beats)
        ]
        full_script = " ".join(b.narration for b in beats)
        return ProductionPlan(
            title_seed=concept.title,
            roblox_game=g,
            universe_id=concept.universe_id,
            format_archetype=concept.format_archetype,
            hook_text=concept.hook_text,
            full_script=full_script,
            loop_ending=concept.loop_ending,
            music_mood="hype_arcade",
            voice_name="en-US-AndrewNeural",
            target_duration_sec=36.8,
            beats=beats,
            hashtags=["#Roblox", "#RobloxShorts", "#GamingShorts", "#Shorts", f"#{re.sub(r'[^A-Za-z0-9]', '', g)}"],
            contains_synthetic_media=True,
        )
