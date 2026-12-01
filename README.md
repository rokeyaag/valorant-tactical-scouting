# Cloud9 x JetBrains: Sky's The Limit Hackathon 2026 — Category 1 (VAL/GC)

VALORANT Tactical Scouting, Utility Placement & Operator Profiler built with Python and JetBrains tools (**JetBrains Air** / **PyCharm** / **Junie**).

## Project Structure

```text
.
├── app.py                  # Starter Streamlit scouting dashboard
├── scripts/
│   └── inspect_grid.py     # CLI tool to inspect GRID .jsonl.zst / .jsonl / .json / .csv schemas
├── data/
│   └── raw/                # Place downloaded GRID files here (gitignored)
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template (if using GRID API)
├── .gitignore              # Keeps GRID data files out of public git commits
└── LICENSE                 # MIT Open-Source License
```

## Setup

1. Open this folder in **PyCharm** / **JetBrains Air**.
2. Create and activate a Python virtual environment, then install dependencies:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Place downloaded GRID VALORANT files into `data/raw/` (never commit raw GRID files).
4. Inspect the schema of your GRID data:
   ```bash
   python scripts/inspect_grid.py
   ```
5. Run the Streamlit dashboard:
   ```bash
   streamlit run app.py
   ```

## JetBrains Workflow Notes
- `.idea/`, `.junie/`, and `.air/` directories are intentionally allowed in `.gitignore` so tool usage evidence can be included in the submission repository.
