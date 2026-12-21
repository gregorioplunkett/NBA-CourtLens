# 🏀 NBA CourtLens — Shot-Chart, Play-by-Play & xFG% Analytics Dashboard

Interactive NBA analytics platform built in Python with **Streamlit**, **Plotly**, **SQLite**, **`nba_api`**, and **scikit-learn**. Designed as a modular, portfolio-ready data engineering & sports analytics application.

## Features

- **🎯 Shot Chart Explorer**: Interactive vector NBA half-court with Made/Missed scatter plots, 2D density contour heatmaps, and zone efficiency bubbles. Filter by quarter, *clutch time* (Q4/OT ≤ 5:00), shot value (2PT/3PT), action category, court zone, and distance.
- **⏱️ Play-by-Play Game Center**: Minute-by-minute *Lead Tracker* (score margin flow), quarter-by-quarter scoring splits, automated scoring-run detection (≥ +8 net swing), synchronized game shot charts, and a searchable play-by-play event log.
- **⚔️ Head-to-Head Comparison**: Side-by-side shot charts, KPI deltas (`FG%`, `eFG%`, `PPS`), and zone efficiency bar charts comparing any two NBA players or teams.
- **🧠 Shot Quality & xFG% Lab**: Cross-validated **Logistic Regression** and **Random Forest** models predicting Expected Field Goal % (`xFG%`) from distance, distance², shot angle, coordinates, action category, zone, period, and clock — plus calibration curves, feature importance, log-odds coefficients, and a *Shot Making Over Expected* (`FG% - xFG%`) leaderboard.
- **💾 Cache-First Architecture**: Polite `nba_api` wrapper with retry/backoff and normalized **SQLite** storage (`teams`, `players`, `games`, `shots`, `play_by_play`, `sync_log`) so repeated queries load instantaneously from disk.

## Architecture

```text
nba_api (NBA Stats) ──▶ Resilient ETL (retry + rate limit) ──▶ SQLite Cache
                                                                    │
Streamlit Multipage UI ◀── Plotly Vector Court & PBP ◀── Analytics & xFG% ML
```

## Project Structure

```text
├── app/
│   ├── main.py                  # Home & On-Demand NBA Data Sync Hub
│   ├── ui_helpers.py            # Shared CSS & Streamlit cached loaders
│   └── pages/
│       ├── 1_Shot_Chart.py      # Interactive Shot Chart Explorer
│       ├── 2_Play_by_Play.py    # Play-by-Play Game Center & Lead Tracker
│       ├── 3_Head_to_Head.py    # Player/Team Head-to-Head Comparison
│       └── 4_Shot_Quality.py    # xFG% Modeling & Calibration Lab
├── src/
│   ├── config.py                # Paths, NBA season helpers, featured players
│   ├── data/
│   │   ├── db.py                # Normalized SQLite schema & query helpers
│   │   ├── nba_client.py        # nba_api wrapper (ShotChartDetail, PlayByPlayV3/V2, LeagueGameFinder)
│   │   └── etl.py               # Cache-first sync orchestration
│   ├── analytics/
│   │   ├── metrics.py           # FG%, 3P%, eFG%, PPS, zone & distance splits
│   │   ├── pbp_metrics.py       # Lead changes, quarter splits, scoring runs
│   │   └── xfg_model.py         # Logistic Regression & Random Forest xFG% pipeline
│   └── viz/
│       ├── court.py             # Vector NBA half-court geometry in Plotly
│       ├── shot_charts.py       # Scatter, density contour, zone bubbles & comparisons
│       └── pbp_charts.py        # Lead tracker & quarter scoring charts
├── scripts/
│   ├── seed_data.py             # CLI to seed latest NBA season & featured players
│   └── train_xfg.py             # CLI to train & evaluate xFG% models
└── tests/
    ├── test_metrics.py
    └── test_xfg_model.py
```

## Quickstart

```bash
# 1. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Seed SQLite with the latest NBA season, featured players, and sample games
python scripts/seed_data.py --games 3

# 4. Train xFG% Shot Quality models
python scripts/train_xfg.py

# 5. Launch the Streamlit dashboard
streamlit run app/main.py
```

## Running Tests

```bash
pytest -v
```
