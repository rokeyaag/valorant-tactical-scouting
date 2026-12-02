# Cloud9 x JetBrains: Sky's The Limit Hackathon 2026 — Category 1 (VAL/GC)

VALORANT Tactical Scouting, Utility Placement & Operator Profiler built with Python, Streamlit, and **PyCharm** (`.idea/` committed).

- **Live Demo:** https://valorant-tactical-scouting.streamlit.app *(runs in synthetic preview mode when local GRID files are absent)*

## Features
- **Coach Brief:** Automated, data-grounded pre-match scouting bullets, Head-to-Head comparison vs opponents, Map & Agent breakdown, and roster summaries for any team in the GRID dataset (`Cloud9`, `Cloud9 GC`, VCT Americas, Masters, Game Changers).
- **Utility Placement Engine:** Streams GRID series feeds joined with `val-ability-supplements` 3D coordinates and aim vectors (`view`), projects casts onto top-down VALORANT minimaps with **Dots + Aim Rays** and **Density Heatmap** layers, analyzes round-tempo distributions, and clusters recurring utility setups with CSV export.
- **Operator Tendency Profiler:** Tracks Operator and sniper purchases (`round-ended-freezetime` inventory + pickups), buy-tier tendencies (`Full Buy` vs `Half / Force`), Opening Duel win rates, and engagement positions on minimaps.

## Project Structure

```text
.
├── app.py                  # Streamlit tactical scouting dashboard
├── src/
│   ├── grid_loader.py      # Streaming parser for .jsonl.zst GRID feeds & ability supplements
│   └── scouting.py         # Coordinate transforms, clustering, Operator profiler & coach brief
├── tests/
│   └── test_scouting.py    # Unit tests (python -m unittest discover -s tests -v)
├── scripts/
│   ├── inspect_grid.py     # CLI tool to inspect GRID .jsonl.zst / .jsonl / .json / .csv schemas
│   └── fetch_maps.py       # Downloads top-down minimaps & transform scalars from valorant-api.com
├── assets/
│   └── maps/               # Top-down VALORANT minimap PNGs + maps_meta.json
├── docs/                   # Devpost submission write-up & workflow templates
├── data/
│   └── raw/                # Place downloaded GRID files here (gitignored)
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template
├── .gitignore              # Keeps GRID data files & derived caches out of git
└── LICENSE                 # MIT Open-Source License
```

## Setup

1. Open this folder in **JetBrains Air** / **PyCharm**.
2. Create and activate a Python virtual environment, then install dependencies:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Place the GRID starter dataset into `data/raw/stl-hackathon-2026-grid-starter` (or set `STL_DATA_DIR` to your local clone path). Never commit raw or derived GRID data files.
4. Run the Streamlit dashboard:
   ```powershell
   .\.venv\Scripts\streamlit.exe run app.py
   ```

## Attribution & Notes
- Official esports match data is provided by **GRID** for the Sky's The Limit 2026 Hackathon.
- Top-down minimap assets and coordinate scalars in `assets/maps/` are sourced from [valorant-api.com](https://valorant-api.com) under Riot Games' community developer policies.
- `.idea/`, `.junie/`, and `.air/` directories are intentionally allowed in `.gitignore` so JetBrains tool usage evidence can be committed.
