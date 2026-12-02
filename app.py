"""Cloud9 x JetBrains Sky's The Limit Hackathon 2026 — VALORANT Tactical Scouting."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

from src.grid_loader import load_metadata, resolve_data_dir
from src.scouting import (
    aggregate_series_bundle,
    compute_map_agent_breakdown,
    compute_operator_profile,
    compute_team_comparison,
    compute_utility_clusters,
    generate_coach_brief,
    load_minimap_data_uri,
)

st.set_page_config(
    page_title="C9 x JetBrains | VALORANT Tactical Scouting",
    page_icon=":material/radar:",
    layout="wide",
)


@st.cache_data(ttl="30m")
def cached_load_metadata(data_dir_str: str) -> dict[str, pd.DataFrame]:
    """Load and cache VALORANT metadata tables from the local GRID repository."""
    return load_metadata(Path(data_dir_str))


@st.cache_data(ttl="30m", max_entries=12)
def cached_load_series_bundle(
    data_dir_str: str,
    series_rows: tuple[tuple[str, str, str], ...],
) -> dict[str, Any]:
    """Parse and cache selected GRID VALORANT series and ability supplements."""
    meta = cached_load_metadata(data_dir_str)
    rows = [
        {"series_id": sid, "file": fpath, "ability_supplement": supp}
        for sid, fpath, supp in series_rows
    ]
    return aggregate_series_bundle(
        Path(data_dir_str),
        rows,
        games_df=meta["games"],
        rosters_df=meta["rosters"],
    )


@st.cache_data(ttl="60m")
def cached_minimap_uri(map_name: str) -> str | None:
    """Load and cache base64 top-down minimap URI for a map."""
    return load_minimap_data_uri(map_name)


def _minimap_bg_layer(map_name: str, size_px: int = 500) -> alt.Chart | None:
    """Create a square Altair image layer aligned to [0, 100] x [0, 100]."""
    uri = cached_minimap_uri(map_name)
    if not uri:
        return None
    bg_df = pd.DataFrame([{"x": 50.0, "y": 50.0, "img": uri}])
    return (
        alt.Chart(bg_df)
        .mark_image(width=size_px, height=size_px, opacity=0.92)
        .encode(
            x=alt.X("x:Q", scale=alt.Scale(domain=[0, 100]), axis=None),
            y=alt.Y("y:Q", scale=alt.Scale(domain=[0, 100]), axis=None),
            url="img:N",
        )
    )


def synthetic_demo_bundle() -> dict[str, Any]:
    """Fallback synthetic sample when local GRID data is not available."""
    abilities = pd.DataFrame(
        [
            {"series_id": "demo", "game_id": "g1", "round_num": 1, "seconds_in_round": 6.4, "round_phase": "Early (<15s)", "team_name": "Cloud9", "side": "defender", "player_name": "Xeppaa", "agent": "Sova", "ability": "recon-bolt", "slot": "ABILITY_2", "norm_x": 66.0, "norm_y": 72.0, "aim_x": 61.5, "aim_y": 76.5, "map_name": "Ascent", "quality": "ok", "pos_source": "supplement"},
            {"series_id": "demo", "game_id": "g1", "round_num": 2, "seconds_in_round": 24.1, "round_phase": "Mid (15-45s)", "team_name": "Cloud9", "side": "attacker", "player_name": "v1c", "agent": "Omen", "ability": "dark-cover", "slot": "ABILITY_2", "norm_x": 64.0, "norm_y": 62.0, "aim_x": 67.0, "aim_y": 67.5, "map_name": "Ascent", "quality": "ok", "pos_source": "supplement"},
            {"series_id": "demo", "game_id": "g1", "round_num": 3, "seconds_in_round": 52.0, "round_phase": "Post-Plant", "team_name": "Cloud9", "side": "attacker", "player_name": "mitch", "agent": "Killjoy", "ability": "lockdown", "slot": "ULTIMATE", "norm_x": 31.0, "norm_y": 71.0, "aim_x": 34.5, "aim_y": 74.0, "map_name": "Ascent", "quality": "ok", "pos_source": "supplement"},
        ]
    )
    kills = pd.DataFrame(
        [
            {"series_id": "demo", "game_id": "g1", "round_num": 4, "seconds_in_round": 11.2, "killer_name": "OXY", "killer_team_name": "Cloud9", "killer_side": "defender", "victim_name": "Opponent_A", "victim_team_name": "Opponent", "victim_side": "attacker", "is_operator_kill": True, "is_first_kill": True, "victim_had_operator": False, "killer_norm_x": 70.0, "killer_norm_y": 65.0, "victim_norm_x": 73.0, "victim_norm_y": 54.0, "map_name": "Ascent"},
            {"series_id": "demo", "game_id": "g1", "round_num": 7, "seconds_in_round": 18.5, "killer_name": "Opponent_B", "killer_team_name": "Opponent", "killer_side": "attacker", "victim_name": "OXY", "victim_team_name": "Cloud9", "victim_side": "defender", "is_operator_kill": False, "is_first_kill": True, "victim_had_operator": True, "killer_norm_x": 48.0, "killer_norm_y": 52.0, "victim_norm_x": 52.0, "victim_norm_y": 60.0, "map_name": "Ascent"},
        ]
    )
    op_summary = pd.DataFrame(
        [
            {"team_name": "Cloud9", "player_id": "demo1", "player_name": "OXY", "total_rounds": 24, "full_buy_rounds": 15, "op_rounds": 10, "any_sniper_rounds": 11, "def_op_rounds": 7, "atk_op_rounds": 3, "op_kills": 9, "op_deaths": 4, "op_first_kills": 5, "op_first_deaths": 2, "op_buy_rate_pct": 41.7, "avg_op_kill_sec": 19.4},
        ]
    )
    side_buy = pd.DataFrame(
        [
            {"side": "defender", "buy_tier": "Full Buy", "player_rounds": 40, "op_rounds": 7, "sniper_rounds": 7, "op_rate_pct": 17.5},
            {"side": "attacker", "buy_tier": "Full Buy", "player_rounds": 35, "op_rounds": 3, "sniper_rounds": 3, "op_rate_pct": 8.6},
        ]
    )
    ab_all = pd.concat(
        [
            abilities,
            pd.DataFrame(
                [
                    {"series_id": "demo", "game_id": "g1", "round_num": 1, "seconds_in_round": 19.0, "round_phase": "Mid (15-45s)", "team_name": "Opponent", "side": "attacker", "player_name": "Opp_1", "agent": "Sova", "ability": "recon-bolt", "slot": "ABILITY_2", "norm_x": 40.0, "norm_y": 50.0, "aim_x": 45.0, "aim_y": 53.0, "map_name": "Ascent", "quality": "ok", "pos_source": "supplement"},
                ]
            ),
        ],
        ignore_index=True,
    )
    loadouts = pd.DataFrame(
        [
            {"team_name": "Cloud9", "map_name": "Ascent", "round_num": 4, "has_operator": True},
            {"team_name": "Opponent", "map_name": "Ascent", "round_num": 4, "has_operator": False},
        ]
    )
    return {"abilities": abilities, "ab_all": ab_all, "loadouts": loadouts, "kills": kills, "op_summary": op_summary, "side_buy": side_buy}


def render_spatial_utility_chart(
    df: pd.DataFrame,
    map_label: str,
    layer_mode: str = "Dots + Aim Rays",
) -> None:
    """Plot utility casts with minimap background, aim-direction rays, and density heatmap."""
    plot_df = df.dropna(subset=["norm_x", "norm_y"]).copy()
    if plot_df.empty:
        st.info("No spatial coordinates matched the current filters.")
        return

    # If All Maps is active, let the user focus on a specific map so the minimap aligns 1:1.
    unique_maps = sorted(plot_df["map_name"].dropna().unique().tolist())
    active_map = map_label
    if map_label == "All Maps" and unique_maps:
        most_common_map = plot_df["map_name"].value_counts().index[0]
        active_map = st.selectbox(
            "Minimap view",
            options=unique_maps,
            index=unique_maps.index(most_common_map),
            key="util_minimap_select",
        )
        plot_df = plot_df[plot_df["map_name"] == active_map]

    size_px = 500
    bg_layer = _minimap_bg_layer(active_map, size_px=size_px)
    layers: list[alt.Chart] = []
    if bg_layer is not None:
        layers.append(bg_layer)

    if layer_mode in ("Density Heatmap", "Both"):
        heatmap = (
            alt.Chart(plot_df)
            .mark_rect(opacity=0.65)
            .encode(
                x=alt.X("norm_x:Q", bin=alt.Bin(step=5), scale=alt.Scale(domain=[0, 100]), axis=None if bg_layer else alt.Axis(title="Map X")),
                y=alt.Y("norm_y:Q", bin=alt.Bin(step=5), scale=alt.Scale(domain=[0, 100]), axis=None if bg_layer else alt.Axis(title="Map Y")),
                color=alt.Color("count():Q", scale=alt.Scale(scheme="inferno"), title="Cast density"),
                tooltip=["count():Q"],
            )
        )
        layers.append(heatmap)

    if layer_mode in ("Dots + Aim Rays", "Both"):
        if "aim_x" in plot_df.columns and "aim_y" in plot_df.columns:
            rays_df = plot_df.dropna(subset=["aim_x", "aim_y"])
            if not rays_df.empty:
                rays = (
                    alt.Chart(rays_df)
                    .mark_rule(strokeWidth=2.0, opacity=0.75)
                    .encode(
                        x=alt.X("norm_x:Q", scale=alt.Scale(domain=[0, 100])),
                        y=alt.Y("norm_y:Q", scale=alt.Scale(domain=[0, 100])),
                        x2="aim_x:Q",
                        y2="aim_y:Q",
                        color=alt.Color("agent:N", title="Agent"),
                    )
                )
                layers.append(rays)

        points = (
            alt.Chart(plot_df)
            .mark_circle(size=85, opacity=0.9, stroke="#111111", strokeWidth=0.8)
            .encode(
                x=alt.X("norm_x:Q", scale=alt.Scale(domain=[0, 100]), axis=None if bg_layer else alt.Axis(title="Map X")),
                y=alt.Y("norm_y:Q", scale=alt.Scale(domain=[0, 100]), axis=None if bg_layer else alt.Axis(title="Map Y")),
                color=alt.Color("agent:N", title="Agent"),
                tooltip=[
                    "map_name:N",
                    "round_num:Q",
                    "side:N",
                    "player_name:N",
                    "agent:N",
                    "ability:N",
                    "round_phase:N",
                    "seconds_in_round:Q",
                    "pos_source:N",
                ],
            )
        )
        layers.append(points)

    chart = (
        alt.layer(*layers)
        .resolve_scale(color="independent")
        .properties(
            width=size_px,
            height=size_px,
            title=f"Utility placement ({layer_mode}) — {active_map} ({len(plot_df)} casts)",
        )
    )
    if bg_layer is None:
        chart = chart.interactive()
    st.altair_chart(chart, width="content", alt=f"Utility cast visualization ({layer_mode}) for {active_map}")


def render_tempo_chart(df: pd.DataFrame) -> None:
    """Plot ability usage distribution across seconds into the round."""
    timed = df.dropna(subset=["seconds_in_round"]).copy()
    if timed.empty:
        st.info("No post-freezetime timestamps available for selected casts.")
        return

    chart = (
        alt.Chart(timed)
        .mark_bar()
        .encode(
            x=alt.X("seconds_in_round:Q", bin=alt.Bin(step=5), title="Seconds after freeze time"),
            y=alt.Y("count():Q", title="Ability casts"),
            color=alt.Color("side:N", title="Side"),
            tooltip=["count():Q", "side:N"],
        )
        .properties(height=300, title="Utility tempo distribution across rounds")
    )
    st.altair_chart(chart, width="stretch", alt="Utility tempo distribution across round seconds")


def render_sniper_map_chart(kills_df: pd.DataFrame, team_name: str, map_label: str) -> None:
    """Plot Operator kill and death positions on normalized map coordinates."""
    if kills_df.empty:
        st.info("No kill coordinate telemetry in the selected scope.")
        return

    rows: list[dict[str, Any]] = []
    op_kills = kills_df[
        kills_df["is_operator_kill"]
        & ((kills_df["killer_team_name"] == team_name) if team_name != "All Teams" else True)
    ]
    for r in op_kills.dropna(subset=["killer_norm_x", "killer_norm_y"]).itertuples(index=False):
        rows.append(
            {
                "x": r.killer_norm_x,
                "y": r.killer_norm_y,
                "outcome": "Operator Kill (First Kill)" if r.is_first_kill else "Operator Kill",
                "player": r.killer_name,
                "map": r.map_name,
                "round": r.round_num,
                "side": r.killer_side,
                "sec": r.seconds_in_round,
            }
        )

    op_deaths = kills_df[
        kills_df["victim_had_operator"]
        & ((kills_df["victim_team_name"] == team_name) if team_name != "All Teams" else True)
    ]
    for r in op_deaths.dropna(subset=["victim_norm_x", "victim_norm_y"]).itertuples(index=False):
        rows.append(
            {
                "x": r.victim_norm_x,
                "y": r.victim_norm_y,
                "outcome": "Died Holding Operator",
                "player": r.victim_name,
                "map": r.map_name,
                "round": r.round_num,
                "side": r.victim_side,
                "sec": r.seconds_in_round,
            }
        )

    if not rows:
        st.info("No Operator kills or deaths recorded for this filter selection.")
        return

    df_plot = pd.DataFrame(rows)
    unique_maps = sorted(df_plot["map"].dropna().unique().tolist())
    active_map = map_label
    if map_label == "All Maps" and unique_maps:
        most_common_map = df_plot["map"].value_counts().index[0]
        active_map = st.selectbox(
            "Operator minimap",
            options=unique_maps,
            index=unique_maps.index(most_common_map),
            key="op_minimap_select",
        )
        df_plot = df_plot[df_plot["map"] == active_map]

    size_px = 460
    bg_layer = _minimap_bg_layer(active_map, size_px=size_px)
    points = (
        alt.Chart(df_plot)
        .mark_point(filled=True, size=130, stroke="#111111", strokeWidth=0.8)
        .encode(
            x=alt.X("x:Q", scale=alt.Scale(domain=[0, 100]), axis=None if bg_layer else alt.Axis(title="Map X")),
            y=alt.Y("y:Q", scale=alt.Scale(domain=[0, 100]), axis=None if bg_layer else alt.Axis(title="Map Y")),
            color=alt.Color("outcome:N", title="Engagement"),
            shape=alt.Shape("side:N", title="Side"),
            tooltip=["player:N", "outcome:N", "map:N", "round:Q", "side:N", "sec:Q"],
        )
    )
    chart = (
        alt.layer(bg_layer, points) if bg_layer is not None else points.interactive()
    ).properties(
        width=size_px,
        height=size_px,
        title=f"Operator engagement positions — {active_map}",
    )
    st.altair_chart(chart, width="content", alt=f"Operator engagement positions on {active_map}")


# --- Main App ---
st.title("VALORANT Tactical Scouting & Operator Profiler")
st.caption("Cloud9 x JetBrains: Sky's The Limit Hackathon 2026 — Category 1 (VAL/GC) | Powered by GRID")

data_dir = resolve_data_dir()

if data_dir is None:
    st.warning(
        "Local GRID starter dataset was not found (`data/raw/stl-hackathon-2026-grid-starter`). "
        "Showing synthetic preview data.",
        icon=":material/warning:",
    )
    demo = synthetic_demo_bundle()
    ab_df = demo["abilities"]
    ab_all = demo["ab_all"]
    loadouts_all = demo["loadouts"]
    op_summary = demo["op_summary"]
    side_buy = demo["side_buy"]
    kills_df = demo["kills"]
    kills_all = demo["kills"]
    selected_team = "Cloud9"
    selected_map = "Ascent"
    series_count = 1
else:
    meta = cached_load_metadata(str(data_dir))
    series_df = meta["series"]
    teams_list = sorted(meta["teams"]["name"].dropna().unique().tolist())
    default_team_idx = teams_list.index("Cloud9") if "Cloud9" in teams_list else 0

    with st.sidebar:
        st.header("Match Scope")
        selected_team = st.selectbox("Target team", options=teams_list, index=default_team_idx)

        games_df = meta["games"]
        matching_sids = set(
            games_df.loc[
                (games_df["team1_name"] == selected_team) | (games_df["team2_name"] == selected_team),
                "series_id",
            ].astype(str)
        )
        team_series = series_df[series_df["series_id"].isin(matching_sids)].copy()
        if team_series.empty:
            team_series = series_df[series_df["teams"].str.contains(selected_team, regex=False, na=False)].copy()
        if team_series.empty:
            team_series = series_df.head(20)

        events_list = ["All Events"] + sorted(team_series["event"].dropna().unique().tolist())
        selected_event = st.selectbox("Tournament / event", options=events_list)
        if selected_event != "All Events":
            team_series = team_series[team_series["event"] == selected_event]

        team_series = team_series.sort_values("scheduled_start", ascending=False)
        series_options = {
            f"{row.series_id} | {row.teams} ({row.scheduled_start[:10]})": (
                str(row.series_id),
                str(row.file),
                str(row.ability_supplement) if pd.notna(row.ability_supplement) else "",
            )
            for row in team_series.itertuples(index=False)
        }
        option_labels = list(series_options.keys())
        default_labels = option_labels[: min(2, len(option_labels))]
        picked_labels = st.multiselect(
            "Series to analyze (1-6 recommended)",
            options=option_labels,
            default=default_labels,
        )

        if not picked_labels:
            st.info("Select at least one series in the sidebar to analyze.")
            st.stop()

        selected_tuples = tuple(series_options[lbl] for lbl in picked_labels)
        series_count = len(selected_tuples)

    with st.spinner("Streaming and joining GRID feeds + 3D ability supplements..."):
        bundle = cached_load_series_bundle(str(data_dir), selected_tuples)

    ab_all = bundle["abilities"]
    kills_all = bundle["kills"]
    loadouts_all = bundle["loadouts"]

    ab_team = ab_all[ab_all["team_name"] == selected_team] if not ab_all.empty else ab_all
    available_maps = sorted(
        set(ab_team["map_name"].dropna().unique().tolist())
        | set(loadouts_all[loadouts_all["team_name"] == selected_team]["map_name"].dropna().unique().tolist() if not loadouts_all.empty else [])
    )

    with st.sidebar:
        selected_map = st.selectbox("Map filter", options=["All Maps"] + available_maps)
        selected_side = st.segmented_control(
            "Side filter",
            options=["All", "attacker", "defender"],
            default="All",
        )

    ab_df = ab_team.copy()
    kills_df = kills_all.copy()
    if selected_map != "All Maps":
        if not ab_df.empty:
            ab_df = ab_df[ab_df["map_name"] == selected_map]
        if not kills_df.empty:
            kills_df = kills_df[kills_df["map_name"] == selected_map]
    if selected_side and selected_side != "All" and not ab_df.empty:
        ab_df = ab_df[ab_df["side"] == selected_side]

    op_summary, side_buy = compute_operator_profile(
        loadouts_all,
        kills_all,
        team_filter=selected_team,
        map_filter=selected_map,
    )

clusters_df = compute_utility_clusters(ab_df)

# --- Top KPI Row ---
total_casts = len(ab_df)
supp_casts = int((ab_df["pos_source"] == "supplement").sum()) if not ab_df.empty else 0
total_op_rounds = int(op_summary["op_rounds"].sum()) if not op_summary.empty else 0
total_op_fk = int(op_summary["op_first_kills"].sum()) if not op_summary.empty else 0
total_op_fd = int(op_summary["op_first_deaths"].sum()) if not op_summary.empty else 0
op_duel_rate = f"{(total_op_fk / (total_op_fk + total_op_fd)) * 100:.1f}%" if (total_op_fk + total_op_fd) > 0 else "N/A"

with st.container(horizontal=True):
    st.metric("Series loaded", series_count, border=True)
    st.metric("Tracked ability casts", f"{total_casts:,}", border=True)
    st.metric("3D supplement joins", f"{supp_casts:,}", border=True)
    st.metric("Operator rounds", total_op_rounds, border=True)
    st.metric("Op opening duel win rate", op_duel_rate, border=True)

view = st.segmented_control(
    "Scouting view",
    options=[
        "Coach Brief",
        "Utility Placement Engine",
        "Operator Tendency Profiler",
    ],
    default="Coach Brief",
    key="scouting_view",
    label_visibility="collapsed",
)

if view == "Coach Brief":
    with st.container(border=True):
        st.subheader(f"Pre-match scouting brief — {selected_team} ({selected_map})")
        for bullet in generate_coach_brief(selected_team, ab_df, op_summary, clusters_df):
            st.markdown(f"- {bullet}")

    h2h_df = compute_team_comparison(ab_all, loadouts_all, kills_all, selected_team, selected_map)
    map_breakdown_df = compute_map_agent_breakdown(ab_df)

    if not h2h_df.empty or not map_breakdown_df.empty:
        col_h2h, col_mb = st.columns(2)
        with col_h2h:
            with st.container(border=True):
                st.markdown(f"**Head-to-head vs opponents ({selected_map})**")
                if h2h_df.empty:
                    st.info("No head-to-head data available.")
                else:
                    st.dataframe(
                        h2h_df,
                        hide_index=True,
                        width="stretch",
                        alt=f"Head-to-head tactical comparison for {selected_team} versus opponents",
                    )
        with col_mb:
            with st.container(border=True):
                st.markdown("**Map & agent breakdown**")
                if map_breakdown_df.empty:
                    st.info("No map/agent ability data available.")
                else:
                    st.dataframe(
                        map_breakdown_df,
                        hide_index=True,
                        width="stretch",
                        alt=f"Map and agent ability breakdown for {selected_team}",
                    )

    col_left, col_right = st.columns(2)
    with col_left:
        with st.container(border=True):
            st.markdown("**Top recurring utility setups**")
            if clusters_df.empty:
                st.info("No recurring utility clusters found.")
            else:
                st.dataframe(
                    clusters_df.head(10),
                    hide_index=True,
                    width="stretch",
                    alt="Top recurring utility setup clusters",
                )
    with col_right:
        with st.container(border=True):
            st.markdown("**Operator / sniper roster summary**")
            if op_summary.empty:
                st.info("No Operator or sniper rounds found in selected matches.")
            else:
                st.dataframe(
                    op_summary[
                        [
                            "player_name",
                            "total_rounds",
                            "op_rounds",
                            "op_buy_rate_pct",
                            "op_kills",
                            "op_first_kills",
                            "op_first_deaths",
                        ]
                    ],
                    hide_index=True,
                    width="stretch",
                    alt="Operator player tendency summary",
                )

elif view == "Utility Placement Engine":
    if ab_df.empty:
        st.info("No ability casts match the current team/map/side filters.")
    else:
        f1, f2, f3 = st.columns(3)
        with f1:
            agents = ["All"] + sorted(ab_df["agent"].dropna().unique().tolist())
            pick_agent = st.selectbox("Agent", agents)
        filtered_ab = ab_df if pick_agent == "All" else ab_df[ab_df["agent"] == pick_agent]
        with f2:
            abilities = ["All"] + sorted(filtered_ab["ability"].dropna().unique().tolist())
            pick_ability = st.selectbox("Ability", abilities)
        if pick_ability != "All":
            filtered_ab = filtered_ab[filtered_ab["ability"] == pick_ability]
        with f3:
            phases = ["All"] + sorted(filtered_ab["round_phase"].dropna().unique().tolist())
            pick_phase = st.selectbox("Round phase", phases)
        if pick_phase != "All":
            filtered_ab = filtered_ab[filtered_ab["round_phase"] == pick_phase]

        layer_mode = st.segmented_control(
            "Minimap layer",
            options=["Dots + Aim Rays", "Density Heatmap", "Both"],
            default="Dots + Aim Rays",
            key="util_layer_mode",
        ) or "Dots + Aim Rays"

        c_map, c_tempo = st.columns([3, 2])
        with c_map:
            with st.container(border=True):
                render_spatial_utility_chart(filtered_ab, selected_map, layer_mode=layer_mode)
        with c_tempo:
            with st.container(border=True):
                render_tempo_chart(filtered_ab)

        with st.container(border=True):
            st.subheader("Clustered utility zones")
            filtered_clusters = compute_utility_clusters(filtered_ab)
            st.dataframe(
                filtered_clusters.head(25),
                hide_index=True,
                width="stretch",
                alt="Clustered utility cast zones",
            )
            csv_bytes = filtered_clusters.to_csv(index=False).encode("utf-8")
            st.download_button(
                "Export utility setups (CSV)",
                data=csv_bytes,
                file_name=f"{selected_team.lower().replace(' ', '_')}_utility_setups.csv",
                mime="text/csv",
                icon=":material/download:",
            )

elif view == "Operator Tendency Profiler":
    if op_summary.empty:
        st.info("No Operator/sniper purchases or kills were recorded in the selected scope.")
    else:
        with st.container(border=True):
            st.subheader("Sniper player profiles")
            st.dataframe(
                op_summary,
                hide_index=True,
                width="stretch",
                alt="Detailed sniper player profile table",
            )

        col_sb, col_map = st.columns([2, 3])
        with col_sb:
            with st.container(border=True):
                st.subheader("Operator buy rate by side & economy")
                if not side_buy.empty:
                    sb_chart = (
                        alt.Chart(side_buy)
                        .mark_bar()
                        .encode(
                            x=alt.X("buy_tier:N", title="Buy tier"),
                            y=alt.Y("op_rate_pct:Q", title="Operator rate (% of player-rounds)"),
                            color=alt.Color("side:N", title="Side"),
                            xOffset="side:N",
                            tooltip=["side:N", "buy_tier:N", "op_rounds:Q", "player_rounds:Q", "op_rate_pct:Q"],
                        )
                        .properties(height=360, title="Operator frequency by economy")
                    )
                    st.altair_chart(sb_chart, width="stretch", alt="Operator buy rate by side and economy tier")
        with col_map:
            with st.container(border=True):
                st.subheader("Operator engagement map")
                render_sniper_map_chart(kills_df, selected_team, selected_map)
