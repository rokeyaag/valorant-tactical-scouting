"""Cloud9 x JetBrains Hackathon 2026 — Category 1 (VAL/GC) Starter Dashboard."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

from scripts.inspect_grid import DATA_RAW_DIR, list_data_files, summarize_file

st.set_page_config(
    page_title="C9 x JetBrains | VALORANT Tactical Scouting",
    page_icon="🎯",
    layout="wide",
)


def load_sample_scouting_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return small synthetic data for previewing the UI before GRID files are added."""
    utility_df = pd.DataFrame(
        [
            {"map": "Ascent", "site": "A Site", "agent": "Omen", "ability": "Dark Cover", "x": 68, "y": 32, "round_phase": "Execute", "count": 14},
            {"map": "Ascent", "site": "A Main", "agent": "Sova", "ability": "Recon Bolt", "x": 54, "y": 48, "round_phase": "Early Info", "count": 11},
            {"map": "Ascent", "site": "B Site", "agent": "Killjoy", "ability": "Lockdown", "x": 24, "y": 28, "round_phase": "Post-Plant", "count": 7},
            {"map": "Ascent", "site": "Mid", "agent": "KAY/O", "ability": "ZERO/point", "x": 49, "y": 53, "round_phase": "Default", "count": 12},
            {"map": "Ascent", "site": "B Main", "agent": "Omen", "ability": "Paranoia", "x": 31, "y": 46, "round_phase": "Execute", "count": 9},
        ]
    )
    operator_df = pd.DataFrame(
        [
            {"player": "Sniper_A", "map": "Ascent", "buy_type": "Full Buy", "angle": "A Main Peek", "first_duels": 12, "first_kills": 8, "op_rounds": 15},
            {"player": "Sniper_A", "map": "Ascent", "buy_type": "Full Buy", "angle": "Mid Catwalk", "first_duels": 7, "first_kills": 4, "op_rounds": 9},
            {"player": "Sniper_A", "map": "Ascent", "buy_type": "Bonus/Force", "angle": "B Main", "first_duels": 5, "first_kills": 2, "op_rounds": 4},
        ]
    )
    return utility_df, operator_df


def render_grid_inspector(files: list[Path]) -> None:
    """Render inspection results for local GRID files in data/raw/."""
    st.subheader("Local GRID Data Inspector")
    if not files:
        st.info(
            f"No GRID files detected in `{DATA_RAW_DIR}` yet. "
            "Place `.jsonl.zst`, `.jsonl`, `.json`, or `.csv` files there to inspect real match schemas."
        )
        return

    selected_file = st.selectbox("Select a GRID data file", files, format_func=lambda p: p.name)
    max_records = st.slider("Records to sample", min_value=50, max_value=2000, value=300, step=50)
    if st.button("Inspect Schema"):
        try:
            summary = summarize_file(selected_file, max_records=max_records)
            st.json(summary)
        except Exception as exc:  # noqa: BLE001
            st.error(f"Could not inspect file: {exc}")


def main() -> None:
    """Render the starter Streamlit tactical scouting dashboard."""
    st.title("VALORANT Tactical Scouting & Profiler (Starter)")
    st.caption("Cloud9 x JetBrains: Sky's The Limit Hackathon 2026 — Category 1 (VAL/GC)")

    grid_files = list_data_files()
    with st.sidebar:
        st.header("Data Source")
        mode = st.radio(
            "Select Mode",
            options=["Preview (Synthetic Sample)", "Inspect Local GRID Files"],
            index=1 if grid_files else 0,
        )
        st.markdown("---")
        st.write(f"Detected files in `data/raw/`: **{len(grid_files)}**")

    if mode == "Inspect Local GRID Files":
        render_grid_inspector(grid_files)
        return

    st.warning("Showing synthetic placeholder data until GRID match files are placed in `data/raw/`.")
    utility_df, operator_df = load_sample_scouting_data()

    tab_util, tab_op = st.tabs(["Utility Placement Engine", "Operator Tendency Profiler"])

    with tab_util:
        st.subheader("Utility Placement Heatmap (Sample Coordinate View)")
        fig = px.scatter(
            utility_df,
            x="x",
            y="y",
            size="count",
            color="agent",
            hover_data=["site", "ability", "round_phase"],
            range_x=[0, 100],
            range_y=[0, 100],
            title="Ascent — Utility Usage Clusters",
        )
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(utility_df, use_container_width=True)

    with tab_op:
        st.subheader("Operator / Sniper Tendency Breakdown")
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Op Rounds", int(operator_df["op_rounds"].sum()))
        col2.metric("Opening Duels", int(operator_df["first_duels"].sum()))
        fk_rate = operator_df["first_kills"].sum() / max(operator_df["first_duels"].sum(), 1)
        col3.metric("Opening Duel Win Rate", f"{fk_rate:.1%}")
        st.dataframe(operator_df, use_container_width=True)


if __name__ == "__main__":
    main()
