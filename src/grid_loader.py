"""Streaming loader for Sky's The Limit 2026 GRID VALORANT dataset."""

from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
from typing import Any, Iterator

import pandas as pd
import zstandard as zstd

DEFAULT_DATA_CANDIDATES = (
    Path("data/raw/stl-hackathon-2026-grid-starter"),
    Path("../stl-hackathon-2026-grid-starter"),
)

SNIPER_WEAPONS = ("operator", "marshal", "outlaw")


def resolve_data_dir(custom_dir: str | Path | None = None) -> Path | None:
    """Locate the extracted GRID starter dataset directory."""
    if custom_dir:
        candidate = Path(custom_dir)
        if (candidate / "val/series.csv").exists():
            return candidate
    env_dir = os.getenv("STL_DATA_DIR")
    if env_dir:
        candidate = Path(env_dir)
        if (candidate / "val/series.csv").exists():
            return candidate
    for candidate in DEFAULT_DATA_CANDIDATES:
        if (candidate / "val/series.csv").exists():
            return candidate
    return None


def read_jsonl_zst(path: Path) -> Iterator[dict[str, Any]]:
    """Stream JSON objects line by line from a .jsonl.zst file."""
    with zstd.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def load_metadata(data_dir: Path) -> dict[str, pd.DataFrame]:
    """Load VALORANT metadata tables from val/series.csv and meta/*.csv."""
    series_df = pd.read_csv(data_dir / "val/series.csv", dtype={"series_id": str})
    games_df = pd.read_csv(data_dir / "meta/games.csv", dtype={"series_id": str, "game_id": str})
    rosters_df = pd.read_csv(
        data_dir / "meta/rosters.csv",
        dtype={"series_id": str, "game_id": str, "team_id": str, "player_id": str},
    )
    teams_df = pd.read_csv(data_dir / "meta/teams.csv", dtype={"team_id": str})

    val_games = games_df[games_df["title"] == "val"].copy()
    val_rosters = rosters_df[rosters_df["title"] == "val"].copy()
    val_teams = teams_df[teams_df["title"] == "val"].copy()

    return {
        "series": series_df,
        "games": val_games,
        "rosters": val_rosters,
        "teams": val_teams,
    }


def _parse_iso_ms(ts: str) -> float:
    """Parse ISO-8601 UTC timestamp to UNIX epoch seconds."""
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()


def _select_supplement_pose(record: dict[str, Any]) -> tuple[dict[str, float] | None, dict[str, float] | None]:
    """Pick the best position and view vector per val-ability-supplements rules."""
    quality = record.get("quality")
    if quality == "gap_exceeded":
        fb = record.get("frame_before")
        fa = record.get("frame_after")
        candidates = [f for f in (fb, fa) if isinstance(f, dict) and f.get("position")]
        if candidates:
            best = min(candidates, key=lambda f: abs(f.get("offset_ms", 10**9)))
            return best.get("position"), best.get("view")
    interp = record.get("interpolated")
    if isinstance(interp, dict):
        return interp.get("position"), interp.get("view")
    return None, None


def _load_ability_supplement(supp_path: Path) -> dict[str, dict[str, Any]]:
    """Index ability-supplement records by grid_event_id for O(1) join."""
    if not supp_path.exists():
        return {}
    casts: dict[str, dict[str, Any]] = {}
    for rec in read_jsonl_zst(supp_path):
        if rec.get("in_grid") and rec.get("grid_event_id"):
            casts[str(rec["grid_event_id"])] = rec
    return casts


def _classify_buy_tier(team_loadout: float) -> str:
    """Classify a team's buy tier from total loadoutValue across 5 players."""
    if team_loadout >= 18500:
        return "Full Buy"
    if team_loadout >= 10000:
        return "Half / Force"
    return "Eco / Thrifty"


def _extract_sniper_weapons(inventory: dict[str, Any] | None) -> list[str]:
    """Return sniper weapon IDs held in a player's inventory."""
    if not isinstance(inventory, dict):
        return []
    found: list[str] = []
    for item in inventory.get("items") or []:
        item_id = str(item.get("id", "")).lower()
        if item_id in SNIPER_WEAPONS:
            found.append(item_id)
    return found


def parse_series_events(
    data_dir: Path,
    series_row: dict[str, Any],
    roster_lookup: dict[tuple[str, str], str] | None = None,
) -> dict[str, Any]:
    """Stream one VALORANT series feed + supplement into tidy DataFrames."""
    series_id = str(series_row["series_id"])
    feed_path = data_dir / str(series_row["file"])
    supp_rel = str(series_row.get("ability_supplement") or "").strip()
    supp_map = _load_ability_supplement(data_dir / supp_rel) if supp_rel else {}

    ability_rows: list[dict[str, Any]] = []
    kill_rows: list[dict[str, Any]] = []
    round_sniper_rows: list[dict[str, Any]] = []
    map_meta: dict[str, dict[str, Any]] = {}

    # Track per-game active round state; handle multi-session or rolled-back games.
    rolled_back_games: set[str] = set()
    current_game_id: str | None = None
    current_round_num: int = 0
    freezetime_end_ts: float | None = None
    bomb_planted_in_round: bool = False
    round_first_duel_seen: set[tuple[str, int]] = set()
    round_loadout_cache: dict[tuple[str, int, str], dict[str, Any]] = {}

    for env in read_jsonl_zst(feed_path):
        occurred_at = env.get("occurredAt", "")
        ts_sec = _parse_iso_ms(occurred_at) if occurred_at else 0.0

        for ev in env.get("events", []):
            ev_type = ev.get("type", "")
            actor = ev.get("actor") or {}
            target = ev.get("target") or {}

            if ev_type == "series-!started-game":
                gid = str(target.get("id") or actor.get("id") or "")
                if gid:
                    rolled_back_games.add(gid)
                continue

            if ev_type == "series-started-game":
                gid = str(target.get("id") or "")
                if gid:
                    current_game_id = gid
                    current_round_num = 0
                    freezetime_end_ts = None
                    bomb_planted_in_round = False

            if ev.get("includesFullState") and ev.get("seriesState"):
                for g in ev["seriesState"].get("games") or []:
                    gid = str(g.get("id", ""))
                    if gid and g.get("map"):
                        m = g["map"]
                        map_meta[gid] = {
                            "game_id": gid,
                            "map_name": str(m.get("name", "unknown")).title(),
                            "bounds": m.get("bounds") or {},
                        }
                    if g.get("started") and not g.get("finished"):
                        current_game_id = gid

            if ev_type == "game-started-round":
                gid = str(actor.get("id") or current_game_id or "")
                current_game_id = gid
                segs = (actor.get("stateDelta") or {}).get("segments") or []
                if segs:
                    current_round_num = int(segs[0].get("sequenceNumber") or (current_round_num + 1))
                else:
                    current_round_num += 1
                freezetime_end_ts = None
                bomb_planted_in_round = False

                m = (actor.get("state") or {}).get("map")
                if gid and isinstance(m, dict):
                    map_meta[gid] = {
                        "game_id": gid,
                        "map_name": str(m.get("name", "unknown")).title(),
                        "bounds": m.get("bounds") or {},
                    }

            elif ev_type == "round-ended-freezetime":
                freezetime_end_ts = ts_sec
                if ev.get("includesFullState") and ev.get("seriesState"):
                    for g in ev["seriesState"].get("games") or []:
                        gid = str(g.get("id", ""))
                        if gid != current_game_id:
                            continue
                        for t in g.get("teams") or []:
                            team_id = str(t.get("id", ""))
                            team_name = str(t.get("name", ""))
                            side = str(t.get("side", ""))
                            team_loadout = float(t.get("loadoutValue") or 0.0)
                            buy_tier = _classify_buy_tier(team_loadout)
                            for p in t.get("players") or []:
                                pid = str(p.get("id", ""))
                                char_info = p.get("character") or {}
                                agent = str(char_info.get("name") or char_info.get("id") or "unknown").title()
                                snipers = _extract_sniper_weapons(p.get("inventory"))
                                key = (gid, current_round_num, pid)
                                round_loadout_cache[key] = {
                                    "series_id": series_id,
                                    "game_id": gid,
                                    "round_num": current_round_num,
                                    "team_id": team_id,
                                    "team_name": team_name,
                                    "side": side,
                                    "player_id": pid,
                                    "player_name": str(p.get("name", "")),
                                    "agent": agent,
                                    "buy_tier": buy_tier,
                                    "team_loadout": team_loadout,
                                    "player_loadout": float(p.get("loadoutValue") or 0.0),
                                    "sniper_weapon": snipers[0] if snipers else None,
                                    "has_operator": "operator" in snipers,
                                    "has_any_sniper": bool(snipers),
                                }

            elif ev_type == "player-completed-plantBomb":
                bomb_planted_in_round = True

            elif ev_type == "player-pickedUp-item" and current_game_id:
                item_id = str(target.get("id", "")).lower()
                if item_id in SNIPER_WEAPONS:
                    pid = str(actor.get("id", ""))
                    key = (current_game_id, current_round_num, pid)
                    if key in round_loadout_cache:
                        round_loadout_cache[key]["has_any_sniper"] = True
                        if item_id == "operator":
                            round_loadout_cache[key]["has_operator"] = True
                            round_loadout_cache[key]["sniper_weapon"] = "operator"

            elif ev_type == "player-used-ability" and current_game_id:
                astate = actor.get("state") or {}
                agame = astate.get("game") or {}
                pid = str(actor.get("id", ""))
                team_id = str(astate.get("teamId", ""))
                ev_id = str(ev.get("id", ""))

                supp = supp_map.get(ev_id)
                pos, view = _select_supplement_pose(supp) if supp else (None, None)
                pos_source = "supplement"
                if pos is None:
                    pos = agame.get("position")
                    pos_source = "grid_2d"

                if not isinstance(pos, dict) or "x" not in pos or "y" not in pos:
                    continue

                sec_in_round = max(0.0, ts_sec - freezetime_end_ts) if freezetime_end_ts else None
                if bomb_planted_in_round:
                    phase = "Post-Plant"
                elif sec_in_round is None:
                    phase = "Buy / Pre-Round"
                elif sec_in_round < 15:
                    phase = "Early (<15s)"
                elif sec_in_round < 45:
                    phase = "Mid (15-45s)"
                else:
                    phase = "Late (45s+)"

                agent_name = (
                    roster_lookup.get((current_game_id, pid), "Unknown")
                    if roster_lookup
                    else "Unknown"
                )
                ability_id = str(target.get("id") or (supp or {}).get("ability") or "unknown")
                slot = str((supp or {}).get("slot") or "UNKNOWN")

                ability_rows.append(
                    {
                        "series_id": series_id,
                        "game_id": current_game_id,
                        "round_num": current_round_num,
                        "occurred_at": occurred_at,
                        "seconds_in_round": round(sec_in_round, 2) if sec_in_round is not None else None,
                        "round_phase": phase,
                        "team_id": team_id,
                        "side": str(astate.get("side", "")),
                        "player_id": pid,
                        "player_name": str(astate.get("name", "")),
                        "agent": agent_name,
                        "ability": ability_id,
                        "slot": slot,
                        "x": float(pos["x"]),
                        "y": float(pos["y"]),
                        "z": float(pos.get("z", 0.0)),
                        "view_x": float(view["x"]) if isinstance(view, dict) and "x" in view else None,
                        "view_y": float(view["y"]) if isinstance(view, dict) and "y" in view else None,
                        "quality": str((supp or {}).get("quality") or "grid_only"),
                        "pos_source": pos_source,
                    }
                )

            elif ev_type == "player-killed-player" and current_game_id:
                astate = actor.get("state") or {}
                tstate = target.get("state") or {}
                agame = astate.get("game") or {}
                tgame = tstate.get("game") or {}
                apos = agame.get("position") or {}
                tpos = tgame.get("position") or {}

                wk = (actor.get("stateDelta") or {}).get("round", {}).get("weaponKills") or {}
                weapon = next(iter(wk.keys()), "unknown").lower()
                is_first_kill = bool((actor.get("stateDelta") or {}).get("round", {}).get("firstKill"))
                duel_key = (current_game_id, current_round_num)
                if is_first_kill:
                    round_first_duel_seen.add(duel_key)

                sec_in_round = max(0.0, ts_sec - freezetime_end_ts) if freezetime_end_ts else None
                killer_pid = str(actor.get("id", ""))
                victim_pid = str(target.get("id", ""))
                killer_cache = round_loadout_cache.get((current_game_id, current_round_num, killer_pid), {})
                victim_cache = round_loadout_cache.get((current_game_id, current_round_num, victim_pid), {})

                kill_rows.append(
                    {
                        "series_id": series_id,
                        "game_id": current_game_id,
                        "round_num": current_round_num,
                        "occurred_at": occurred_at,
                        "seconds_in_round": round(sec_in_round, 2) if sec_in_round is not None else None,
                        "killer_id": killer_pid,
                        "killer_name": str(astate.get("name", "")),
                        "killer_team_id": str(astate.get("teamId", "")),
                        "killer_side": str(astate.get("side", "")),
                        "killer_agent": killer_cache.get("agent", "Unknown"),
                        "killer_buy_tier": killer_cache.get("buy_tier", "Unknown"),
                        "killer_had_operator": bool(killer_cache.get("has_operator", False)),
                        "victim_id": victim_pid,
                        "victim_name": str(tstate.get("name", "")),
                        "victim_team_id": str(tstate.get("teamId", "")),
                        "victim_side": str(tstate.get("side", "")),
                        "victim_had_operator": bool(victim_cache.get("has_operator", False)),
                        "weapon": weapon,
                        "is_sniper_kill": weapon in SNIPER_WEAPONS,
                        "is_operator_kill": weapon == "operator",
                        "is_first_kill": is_first_kill,
                        "killer_x": float(apos["x"]) if "x" in apos else None,
                        "killer_y": float(apos["y"]) if "y" in apos else None,
                        "victim_x": float(tpos["x"]) if "x" in tpos else None,
                        "victim_y": float(tpos["y"]) if "y" in tpos else None,
                    }
                )

    round_sniper_rows = list(round_loadout_cache.values())

    def _drop_rolled_back(df: pd.DataFrame) -> pd.DataFrame:
        if df.empty or not rolled_back_games:
            return df
        return df[~df["game_id"].isin(rolled_back_games)].copy()

    return {
        "abilities": _drop_rolled_back(pd.DataFrame(ability_rows)),
        "kills": _drop_rolled_back(pd.DataFrame(kill_rows)),
        "round_loadouts": _drop_rolled_back(pd.DataFrame(round_sniper_rows)),
        "maps": {gid: m for gid, m in map_meta.items() if gid not in rolled_back_games},
    }
