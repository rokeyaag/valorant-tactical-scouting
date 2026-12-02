# Devpost Submission Guide — Category 1 (VAL/GC)

Copy and customize these sections when filling out the Devpost submission form.

---

## 1. Text Description (Project Overview & JetBrains Tools)

### Project Name
**VALORANT Tactical Scouting & Operator Profiler**

- **Live Demo URL:** https://valorant-tactical-scouting.streamlit.app
- **Public GitHub Repo:** https://github.com/rokeyaag/valorant-tactical-scouting

### Elevator Pitch
An interactive pre-match tactical intelligence platform for VALORANT & Game Changers coaches, turning raw GRID event feeds and 3D ability-cast supplements into minimap utility overlays, aim-ray setups, 2D density heatmaps, Operator tendency profiles, and data-backed match prep briefs.

### Key Features
- **Automated Pre-Match Coach Brief:** Synthesizes utility tempo, signature recurring setups, Head-to-Head team vs opponent comparisons, Map & Agent breakdowns, and primary AWPer metrics for any team (`Cloud9`, `Cloud9 GC`, VCT Americas, Masters, Game Changers) across selected series.
- **Utility Placement Engine (Blueprint 1):** Joins `player-used-ability` GRID events with `val-ability-supplements` 3D position and aim (`view`) telemetry, projecting casts onto official top-down VALORANT minimaps with **Dots + Aim Rays** and **Density Heatmap** layers, plus round-tempo histograms and clustered setup CSV exports.
- **Operator Tendency Profiler (Blueprint 2):** Tracks sniper inventory from `round-ended-freezetime` snapshots and item pickups, breaking down Operator frequency by side (`attacker` / `defender`) and buy tier (`Full Buy` / `Half / Force` / `Eco`), Opening Duel win rates, and engagement positions on the minimap.

### JetBrains Tools Used
- **PyCharm:** Used for Python virtual environment management, code inspections, running and debugging the `unittest` suite (`tests/test_scouting.py`), and managing the project workspace (`.idea/` committed as supporting evidence).
*(Add JetBrains Air / Junie here if you also run a session in Air/Junie before submitting.)*

---

## 2. Methodology Write-up

### Problem
Coaching staff preparing for VCT or Game Changers matches often spend hours scrubbing VODs or maintaining brittle spreadsheets to answer two concrete pre-match questions:
1. *Where and when does the opponent repeatedly deploy utility (smokes, recon, traps) on a given map?*
2. *How aggressively does their primary AWPer invest in and contest space with the Operator across different buy states and sides?*

### Approach
1. **Memory-Safe Streaming Ingestion (`src/grid_loader.py`):** Instead of decompressing ~160 GB of VALORANT logs to disk, the pipeline streams `.jsonl.zst` feeds and `val-ability-supplements/{seriesId}.jsonl.zst` on the fly using `zstandard`. It joins ability casts via `grid_event_id`, applies `gap_exceeded` closest-frame fallback rules, filters out invalid sessions (`session_valid`), and drops rolled-back maps (`series-!started-game`).
2. **Coordinate Projection & Aim Rays (`src/scouting.py`):** Cast and combat coordinates are transformed using Riot's official per-map minimap scalars (`xMultiplier`, `yMultiplier`, `xScalarToAdd`, `yScalarToAdd`) with `map.bounds` fallback, ensuring 1:1 alignment on top-down minimaps while projecting 2D aim vectors (`view_x`, `view_y`).
3. **Coach-Ready Decision Interface (`app.py`):** Built with Streamlit and Altair for fast interactive filtering by team, tournament, series, map, side, agent, ability, and round phase (`Early <15s`, `Mid 15-45s`, `Late 45s+`, `Post-Plant`), with one-click CSV export.

---

## 3. 3-Minute YouTube Demo Video Script

- **0:00 – 0:30 (Hook & Problem):** Introduce yourself and the Category 1 coaching problem—how manual VOD review slows down pre-match prep for VALORANT / Game Changers coaches.
- **0:30 – 1:10 (Coach Brief & Data Scope):** Show `app.py` running locally, selecting `Cloud9` and two VCT series in the sidebar, and highlight the KPI row (`1,737` ability casts, `100%` 3D supplement joins, Operator rounds, Opening Duel win rate) and automated Coach Brief.
- **1:10 – 2:00 (Utility Placement Engine):** Switch to *Utility Placement Engine*, pick a specific map (e.g., `Haven` or `Lotus`), switch between **Dots + Aim Rays**, **Density Heatmap**, and **Both**, filter by agent/ability/round phase, point out the minimap aim vectors + tempo histogram, and click **Export utility setups (CSV)**.
- **2:00 – 2:40 (Operator Tendency Profiler):** Switch to *Operator Tendency Profiler*, show the player table, side-by-economy bar chart, and Operator engagement minimap.
- **2:40 – 3:00 (JetBrains Workflow & Wrap-up):** Briefly show the repository open in **PyCharm**, mention all 8 `unittest` checks passing, show the live Streamlit Cloud demo link, and wrap up.
