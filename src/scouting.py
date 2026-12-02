"""Tactical scouting analytics for VALORANT Utility Placement & Operator Profiling."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import pandas as pd

from src.grid_loader import parse_series_events

MAPS_ASSET_DIR = Path(__file__).resolve().parent.parent / "assets" / "maps"


def load_minimap_metadata() -> dict[str, dict[str, Any]]:
    """Load VALORANT minimap transform scalars from assets/maps/maps_meta.json."""
    meta_file = MAPS_ASSET_DIR / "maps_meta.json"
    if not meta_file.exists():
        return {}
    return json.loads(meta_file.read_text(encoding="utf-8"))


def load_minimap_data_uri(map_name: str) -> str | None:
    """Return a base64 PNG data URI for a map's top-down minimap if available."""
    img_path = MAPS_ASSET_DIR / f"{map_name.strip().lower()}.png"
    if not img_path.exists():
        return None
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def build_roster_lookup(rosters_df: pd.DataFrame) -> dict[tuple[str, str], str]:
    """Map (game_id, player_id) to character/agent display name."""
    lookup: dict[tuple[str, str], str] = {}
    for row in rosters_df.itertuples(index=False):
        gid = str(row.game_id)
        pid = str(row.player_id)
        agent = str(row.character_name or "Unknown").title()
        lookup[(gid, pid)] = agent
    return lookup


def get_valid_game_ids(games_df: pd.DataFrame) -> set[str]:
    """Return game IDs whose feed session is marked valid in meta/games.csv."""
    if games_df.empty or "session_valid" not in games_df.columns:
        return set(games_df["game_id"].astype(str))
    valid_mask = games_df["session_valid"].astype(str).str.lower().isin(["true", "1", "yes"])
    return set(games_df.loc[valid_mask, "game_id"].astype(str))


def normalize_map_coords(
    df: pd.DataFrame,
    maps_meta: dict[str, dict[str, Any]],
    x_col: str = "x",
    y_col: str = "y",
    out_x: str = "norm_x",
    out_y: str = "norm_y",
    include_aim: bool = False,
    ray_length: float = 5.5,
) -> pd.DataFrame:
    """Attach map_name and 0-100 coordinates aligned to VALORANT top-down minimaps."""
    if df.empty:
        return df.copy()

    minimap_meta = load_minimap_metadata()
    out = df.copy()
    map_names: list[str] = []
    norm_xs: list[float | None] = []
    norm_ys: list[float | None] = []
    aim_xs: list[float | None] = []
    aim_ys: list[float | None] = []

    for row in out.itertuples(index=False):
        gid = str(getattr(row, "game_id"))
        meta = maps_meta.get(gid)
        x_val = getattr(row, x_col, None)
        y_val = getattr(row, y_col, None)

        if not meta or x_val is None or y_val is None or pd.isna(x_val) or pd.isna(y_val):
            map_names.append(meta["map_name"] if meta else "Unknown")
            norm_xs.append(None)
            norm_ys.append(None)
            aim_xs.append(None)
            aim_ys.append(None)
            continue

        mname = meta["map_name"]
        map_names.append(mname)
        mm = minimap_meta.get(mname.strip().lower())
        gx, gy = float(x_val), float(y_val)

        if mm and mm.get("xMultiplier"):
            # Official Riot minimap projection (Unreal X/Y swapped; image Y is top-down)
            nx = (gy * float(mm["xMultiplier"]) + float(mm["xScalarToAdd"])) * 100.0
            ny = (1.0 - (gx * float(mm["yMultiplier"]) + float(mm["yScalarToAdd"]))) * 100.0
            x_sign = 1.0 if float(mm["xMultiplier"]) >= 0 else -1.0
            y_sign = 1.0 if float(mm["yMultiplier"]) < 0 else -1.0
        else:
            bounds = meta.get("bounds") or {}
            bmin = bounds.get("min") or {}
            bmax = bounds.get("max") or {}
            x_min, x_max = float(bmin.get("x", 0.0)), float(bmax.get("x", 1.0))
            y_min, y_max = float(bmin.get("y", 0.0)), float(bmax.get("y", 1.0))
            nx = ((gx - x_min) / ((x_max - x_min) or 1.0)) * 100.0
            ny = ((gy - y_min) / ((y_max - y_min) or 1.0)) * 100.0
            x_sign, y_sign = 1.0, 1.0

        nx_r = round(nx, 2)
        ny_r = round(ny, 2)
        norm_xs.append(nx_r)
        norm_ys.append(ny_r)

        if include_aim:
            vx = getattr(row, "view_x", None)
            vy = getattr(row, "view_y", None)
            if vx is not None and vy is not None and not pd.isna(vx) and not pd.isna(vy):
                if mm and mm.get("xMultiplier"):
                    ax = nx_r + float(vy) * x_sign * ray_length
                    ay = ny_r + float(vx) * y_sign * ray_length
                else:
                    ax = nx_r + float(vx) * ray_length
                    ay = ny_r + float(vy) * ray_length
                aim_xs.append(round(ax, 2))
                aim_ys.append(round(ay, 2))
            else:
                aim_xs.append(None)
                aim_ys.append(None)

    out["map_name"] = map_names
    out[out_x] = norm_xs
    out[out_y] = norm_ys
    if include_aim:
        out["aim_x"] = aim_xs
        out["aim_y"] = aim_ys
    return out


def aggregate_series_bundle(
    data_dir: Path,
    series_rows: list[dict[str, Any]],
    games_df: pd.DataFrame,
    rosters_df: pd.DataFrame,
) -> dict[str, Any]:
    """Load and combine multiple VALORANT series into unified scouting DataFrames."""
    roster_lookup = build_roster_lookup(rosters_df)
    valid_gids = get_valid_game_ids(games_df)

    ability_frames: list[pd.DataFrame] = []
    kill_frames: list[pd.DataFrame] = []
    loadout_frames: list[pd.DataFrame] = []
    all_maps: dict[str, dict[str, Any]] = {}

    for row in series_rows:
        parsed = parse_series_events(data_dir, row, roster_lookup=roster_lookup)
        all_maps.update(parsed["maps"])

        for key, bucket in (
            ("abilities", ability_frames),
            ("kills", kill_frames),
            ("round_loadouts", loadout_frames),
        ):
            df = parsed[key]
            if not df.empty:
                if valid_gids:
                    df = df[df["game_id"].isin(valid_gids)].copy()
                if not df.empty:
                    bucket.append(df)

    abilities = pd.concat(ability_frames, ignore_index=True) if ability_frames else pd.DataFrame()
    kills = pd.concat(kill_frames, ignore_index=True) if kill_frames else pd.DataFrame()
    loadouts = pd.concat(loadout_frames, ignore_index=True) if loadout_frames else pd.DataFrame()

    # Build team_id -> team_name lookup from loadouts & rosters
    team_names: dict[str, str] = {}
    if not loadouts.empty:
        for tid, tname in zip(loadouts["team_id"], loadouts["team_name"]):
            if tid and tname:
                team_names[str(tid)] = str(tname)

    if not abilities.empty:
        abilities["team_name"] = abilities["team_id"].map(lambda t: team_names.get(str(t), str(t)))
        abilities = normalize_map_coords(abilities, all_maps, x_col="x", y_col="y", include_aim=True)

    if not kills.empty:
        kills["killer_team_name"] = kills["killer_team_id"].map(lambda t: team_names.get(str(t), str(t)))
        kills["victim_team_name"] = kills["victim_team_id"].map(lambda t: team_names.get(str(t), str(t)))
        kills = normalize_map_coords(kills, all_maps, x_col="killer_x", y_col="killer_y", out_x="killer_norm_x", out_y="killer_norm_y")
        kills = normalize_map_coords(kills, all_maps, x_col="victim_x", y_col="victim_y", out_x="victim_norm_x", out_y="victim_norm_y")

    if not loadouts.empty:
        loadouts["map_name"] = loadouts["game_id"].map(
            lambda gid: (all_maps.get(str(gid)) or {}).get("map_name", "Unknown")
        )

    return {
        "abilities": abilities,
        "kills": kills,
        "loadouts": loadouts,
        "maps": all_maps,
    }


def compute_utility_clusters(abilities_df: pd.DataFrame, bin_size: int = 8) -> pd.DataFrame:
    """Group recurring ability casts into spatial zones on normalized 0-100 map coordinates."""
    if abilities_df.empty:
        return pd.DataFrame()

    valid = abilities_df.dropna(subset=["norm_x", "norm_y"]).copy()
    if valid.empty:
        return pd.DataFrame()

    valid["zone_x"] = ((valid["norm_x"] // bin_size) * bin_size + bin_size / 2).round(1)
    valid["zone_y"] = ((valid["norm_y"] // bin_size) * bin_size + bin_size / 2).round(1)

    grouped = (
        valid.groupby(["map_name", "side", "agent", "ability", "round_phase", "zone_x", "zone_y"], as_index=False)
        .agg(
            casts=("ability", "count"),
            avg_sec=("seconds_in_round", "mean"),
        )
        .sort_values("casts", ascending=False)
    )
    grouped["avg_sec"] = grouped["avg_sec"].round(1)
    return grouped


def compute_operator_profile(
    loadouts_df: pd.DataFrame,
    kills_df: pd.DataFrame,
    team_filter: str | None = None,
    map_filter: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute per-player Operator/Sniper metrics and side/buy-tier splits."""
    if loadouts_df.empty:
        return pd.DataFrame(), pd.DataFrame()

    ld = loadouts_df.copy()
    kf = kills_df.copy() if not kills_df.empty else pd.DataFrame()

    if team_filter and team_filter != "All Teams":
        ld = ld[ld["team_name"] == team_filter]
        if not kf.empty:
            kf_killer = kf[kf["killer_team_name"] == team_filter]
            kf_victim = kf[kf["victim_team_name"] == team_filter]
        else:
            kf_killer = pd.DataFrame()
            kf_victim = pd.DataFrame()
    else:
        kf_killer = kf
        kf_victim = kf

    if map_filter and map_filter != "All Maps":
        ld = ld[ld["map_name"] == map_filter]
        if not kf_killer.empty:
            kf_killer = kf_killer[kf_killer["map_name"] == map_filter]
        if not kf_victim.empty:
            kf_victim = kf_victim[kf_victim["map_name"] == map_filter]

    if ld.empty:
        return pd.DataFrame(), pd.DataFrame()

    player_rounds = (
        ld.groupby(["team_name", "player_id", "player_name"], as_index=False)
        .agg(
            total_rounds=("round_num", "count"),
            full_buy_rounds=("buy_tier", lambda s: int((s == "Full Buy").sum())),
            op_rounds=("has_operator", "sum"),
            any_sniper_rounds=("has_any_sniper", "sum"),
            def_op_rounds=("has_operator", lambda s: int(((s) & (ld.loc[s.index, "side"] == "defender")).sum())),
            atk_op_rounds=("has_operator", lambda s: int(((s) & (ld.loc[s.index, "side"] == "attacker")).sum())),
        )
    )

    op_players = player_rounds[player_rounds["any_sniper_rounds"] > 0].copy()
    if op_players.empty:
        return pd.DataFrame(), pd.DataFrame()

    # Attach kill/death/first-duel stats while holding or shooting Operator
    op_kills_map: dict[str, int] = {}
    op_fk_map: dict[str, int] = {}
    op_deaths_map: dict[str, int] = {}
    op_fd_map: dict[str, int] = {}
    avg_kill_sec_map: dict[str, float] = {}

    if not kf_killer.empty:
        op_k = kf_killer[kf_killer["is_operator_kill"]]
        if not op_k.empty:
            op_kills_map = op_k.groupby("killer_id").size().to_dict()
            op_fk_map = op_k[op_k["is_first_kill"]].groupby("killer_id").size().to_dict()
            avg_kill_sec_map = op_k.groupby("killer_id")["seconds_in_round"].mean().round(1).to_dict()

    if not kf_victim.empty:
        op_d = kf_victim[kf_victim["victim_had_operator"]]
        if not op_d.empty:
            op_deaths_map = op_d.groupby("victim_id").size().to_dict()
            op_fd_map = op_d[op_d["is_first_kill"]].groupby("victim_id").size().to_dict()

    op_players["op_kills"] = op_players["player_id"].map(lambda p: int(op_kills_map.get(p, 0)))
    op_players["op_deaths"] = op_players["player_id"].map(lambda p: int(op_deaths_map.get(p, 0)))
    op_players["op_first_kills"] = op_players["player_id"].map(lambda p: int(op_fk_map.get(p, 0)))
    op_players["op_first_deaths"] = op_players["player_id"].map(lambda p: int(op_fd_map.get(p, 0)))
    op_players["op_buy_rate_pct"] = (
        (op_players["op_rounds"] / op_players["total_rounds"].clip(lower=1)) * 100
    ).round(1)
    op_players["avg_op_kill_sec"] = op_players["player_id"].map(lambda p: avg_kill_sec_map.get(p))
    op_players = op_players.sort_values(["op_rounds", "op_kills"], ascending=False)

    side_buy_summary = (
        ld.groupby(["side", "buy_tier"], as_index=False)
        .agg(
            player_rounds=("round_num", "count"),
            op_rounds=("has_operator", "sum"),
            sniper_rounds=("has_any_sniper", "sum"),
        )
    )
    side_buy_summary["op_rate_pct"] = (
        (side_buy_summary["op_rounds"] / side_buy_summary["player_rounds"].clip(lower=1)) * 100
    ).round(1)

    return op_players, side_buy_summary


def generate_coach_brief(
    team_name: str,
    abilities_df: pd.DataFrame,
    op_summary: pd.DataFrame,
    clusters_df: pd.DataFrame,
) -> list[str]:
    """Produce concise, strictly data-grounded scouting bullets for coaches."""
    bullets: list[str] = []

    if not abilities_df.empty:
        total_casts = len(abilities_df)
        early_casts = int((abilities_df["round_phase"] == "Early (<15s)").sum())
        early_pct = (early_casts / total_casts) * 100.0
        top_agent = abilities_df["agent"].value_counts().index[0]
        top_ability = abilities_df["ability"].value_counts().index[0]
        bullets.append(
            f"**Utility Tempo:** Across **{total_casts}** tracked casts for **{team_name}**, "
            f"**{early_pct:.1f}%** occur in the first 15 seconds (`Early <15s`). Most-used agent: **{top_agent}** "
            f"(top ability: `{top_ability}`)."
        )

    if not clusters_df.empty:
        top = clusters_df.iloc[0]
        timing_note = (
            f"at avg **{top['avg_sec']}s** into the round"
            if pd.notna(top["avg_sec"])
            else f"during **{top['round_phase']}**"
        )
        bullets.append(
            f"**Signature Utility Spot:** `{top['ability']}` on **{top['agent']}** ({top['side']} side on "
            f"**{top['map_name']}**) repeats **{int(top['casts'])}×** around zone `({top['zone_x']}, {top['zone_y']})` "
            f"{timing_note}."
        )

    if not op_summary.empty:
        primary = op_summary.iloc[0]
        total_fd = int(primary["op_first_kills"] + primary["op_first_deaths"])
        fk_rate = f"{(primary['op_first_kills'] / total_fd) * 100:.1f}%" if total_fd > 0 else "N/A"
        bullets.append(
            f"**Primary AWPer:** **{primary['player_name']}** holds an Operator in **{int(primary['op_rounds'])}** rounds "
            f"(**{primary['op_buy_rate_pct']}%** of rounds; Defender: **{int(primary['def_op_rounds'])}**, "
            f"Attacker: **{int(primary['atk_op_rounds'])}**), recording **{int(primary['op_kills'])}** Operator kills "
            f"and an Opening Duel win rate of **{fk_rate}** on the gun."
        )

    if not bullets:
        bullets.append("Load one or more series to generate automated tactical scouting bullets.")
    return bullets


def compute_team_comparison(
    abilities_df: pd.DataFrame,
    loadouts_df: pd.DataFrame,
    kills_df: pd.DataFrame,
    target_team: str,
    map_filter: str = "All Maps",
) -> pd.DataFrame:
    """Compare target team against opponents across the selected series."""
    ab = abilities_df.copy() if not abilities_df.empty else pd.DataFrame()
    ld = loadouts_df.copy() if not loadouts_df.empty else pd.DataFrame()
    kf = kills_df.copy() if not kills_df.empty else pd.DataFrame()

    if map_filter != "All Maps":
        if not ab.empty and "map_name" in ab.columns:
            ab = ab[ab["map_name"] == map_filter]
        if not ld.empty and "map_name" in ld.columns:
            ld = ld[ld["map_name"] == map_filter]
        if not kf.empty and "map_name" in kf.columns:
            kf = kf[kf["map_name"] == map_filter]

    rows: list[dict[str, Any]] = []
    for label, is_target in ((target_team, True), ("Opponents (Combined)", False)):
        ab_sub = ab[ab["team_name"] == target_team] if (not ab.empty and is_target) else (
            ab[ab["team_name"] != target_team] if not ab.empty else pd.DataFrame()
        )
        ld_sub = ld[ld["team_name"] == target_team] if (not ld.empty and is_target) else (
            ld[ld["team_name"] != target_team] if not ld.empty else pd.DataFrame()
        )

        casts = len(ab_sub)
        early_pct = round((int((ab_sub["round_phase"] == "Early (<15s)").sum()) / casts) * 100.0, 1) if casts else 0.0

        op_rounds = int(ld_sub["has_operator"].sum()) if not ld_sub.empty else 0
        player_rounds = len(ld_sub)
        op_rate = round((op_rounds / max(player_rounds, 1)) * 100.0, 1) if player_rounds else 0.0

        if not kf.empty:
            k_sub = kf[kf["killer_team_name"] == target_team] if is_target else kf[kf["killer_team_name"] != target_team]
            v_sub = kf[kf["victim_team_name"] == target_team] if is_target else kf[kf["victim_team_name"] != target_team]
            op_kills = int(k_sub["is_operator_kill"].sum())
            op_fk = int((k_sub["is_operator_kill"] & k_sub["is_first_kill"]).sum())
            op_fd = int((v_sub["victim_had_operator"] & v_sub["is_first_kill"]).sum())
            duel_pct = round((op_fk / (op_fk + op_fd)) * 100.0, 1) if (op_fk + op_fd) > 0 else 0.0
        else:
            op_kills, duel_pct = 0, 0.0

        rows.append(
            {
                "side_group": label,
                "ability_casts": casts,
                "early_util_pct": early_pct,
                "op_rounds": op_rounds,
                "op_buy_pct": op_rate,
                "op_kills": op_kills,
                "op_duel_win_pct": duel_pct,
            }
        )

    return pd.DataFrame(rows)


def compute_map_agent_breakdown(abilities_df: pd.DataFrame) -> pd.DataFrame:
    """Summarize ability casts, unique agents, top agent/ability, and early tempo per map."""
    if abilities_df.empty:
        return pd.DataFrame()

    rows: list[dict[str, Any]] = []
    for map_name, grp in abilities_df.groupby("map_name", sort=False):
        casts = len(grp)
        unique_agents = int(grp["agent"].nunique())
        top_agent = str(grp["agent"].value_counts().index[0]) if not grp["agent"].empty else "Unknown"
        top_ability = str(grp["ability"].value_counts().index[0]) if not grp["ability"].empty else "unknown"
        early_pct = round((int((grp["round_phase"] == "Early (<15s)").sum()) / max(casts, 1)) * 100.0, 1)
        rows.append(
            {
                "map_name": str(map_name),
                "ability_casts": casts,
                "unique_agents": unique_agents,
                "top_agent": top_agent,
                "top_ability": top_ability,
                "early_util_pct": early_pct,
            }
        )

    return pd.DataFrame(rows).sort_values("ability_casts", ascending=False).reset_index(drop=True)
