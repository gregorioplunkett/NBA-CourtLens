"""Shared Streamlit UI helpers, basketball arena CSS/animations, and cached SQLite loaders."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analytics.metrics import enrich_shots_df  # noqa: E402
from src.config import AVAILABLE_SEASONS  # noqa: E402
from src.data import db  # noqa: E402

PALETTE = {
    "gold": "#FFBA49",
    "chalk": "#E8EBF7",
    "arena": "#020402",
    "shot_clock": "#FC2F00",
    "swish": "#27FB6B",
}


def apply_custom_css() -> None:
    """Inject custom basketball arena theme, Gotham 300 typography, and smooth animations."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@300;400;500;600;700&display=swap');

        :root {
            --gold: #FFBA49;
            --chalk: #E8EBF7;
            --arena: #020402;
            --arena-card: #0C0F0D;
            --arena-elevated: #131815;
            --shot-clock: #FC2F00;
            --swish: #27FB6B;
        }

        /* Global Gotham 300 typography (preserving Material Symbols icons) */
        html, body, .stApp, .stMarkdown, p, label, input, select, textarea, button {
            font-family: "Gotham", "Montserrat", sans-serif !important;
            font-style: normal !important;
            font-weight: 300;
            color: var(--chalk);
        }

        [data-testid="stIconMaterial"], .material-symbols-rounded, .material-icons {
            font-family: "Material Symbols Rounded", "Material Icons" !important;
            font-weight: normal !important;
        }

        h1, h2, h3, h4 {
            font-family: "Gotham", "Montserrat", sans-serif !important;
            font-weight: 300 !important;
            letter-spacing: -0.02em;
            color: var(--chalk) !important;
        }

        /* Subtle arena spotlight & court arc ambience */
        .stApp {
            background:
                radial-gradient(900px 420px at 82% -10%, rgba(252, 47, 0, 0.14), transparent 62%),
                radial-gradient(760px 460px at 12% 10%, rgba(255, 186, 73, 0.10), transparent 60%),
                radial-gradient(640px 420px at 55% 105%, rgba(39, 251, 107, 0.06), transparent 65%),
                #020402 !important;
        }

        /* Sidebar styling */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #090C0A 0%, #020402 100%) !important;
            border-right: 1px solid rgba(255, 186, 73, 0.22);
        }

        section[data-testid="stSidebar"] a {
            border-radius: 10px !important;
            transition: transform 0.2s ease, background-color 0.2s ease, border-color 0.2s ease !important;
        }

        section[data-testid="stSidebar"] a:hover {
            background-color: rgba(255, 186, 73, 0.12) !important;
            transform: translateX(3px);
        }

        /* Animations */
        @keyframes playDraw {
            0%   { stroke-dashoffset: 260; opacity: 0.25; }
            65%  { stroke-dashoffset: 0; opacity: 1; }
            100% { stroke-dashoffset: 0; opacity: 0.95; }
        }

        @keyframes passDash {
            to { stroke-dashoffset: -24; }
        }

        @keyframes pulseGlow {
            0%, 100% { box-shadow: 0 0 0 0 rgba(39, 251, 107, 0.45); }
            50%      { box-shadow: 0 0 0 8px rgba(39, 251, 107, 0.0); }
        }

        @keyframes fadeSlideUp {
            from { opacity: 0; transform: translateY(12px); }
            to   { opacity: 1; transform: translateY(0); }
        }

        @keyframes cornerPulse {
            0%, 100% { r: 10; stroke-opacity: 0.9; }
            50%      { r: 13; stroke-opacity: 0.35; }
        }

        @keyframes loadingBounce {
            0%, 100% { transform: translateY(0); }
            50%      { transform: translateY(-6px); }
        }

        /* Hero Jumbotron Container */
        .court-hero {
            position: relative;
            overflow: hidden;
            border-radius: 18px;
            padding: 28px 32px;
            margin-bottom: 22px;
            background:
                linear-gradient(125deg, rgba(16, 20, 17, 0.96) 0%, rgba(2, 4, 2, 0.98) 68%),
                #020402;
            border: 1px solid rgba(255, 186, 73, 0.34);
            box-shadow: 0 18px 42px rgba(0, 0, 0, 0.55);
            animation: fadeSlideUp 0.55s ease-out both;
        }

        .court-hero::before {
            content: "";
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            height: 3px;
            background: linear-gradient(90deg, #FC2F00 0%, #FFBA49 52%, #27FB6B 100%);
        }

        .hero-grid {
            display: grid;
            grid-template-columns: 1.45fr 1fr;
            gap: 24px;
            align-items: center;
        }

        .hero-title {
            font-size: 2.35rem;
            line-height: 1.12;
            margin: 8px 0 12px 0;
            font-weight: 300;
            color: #E8EBF7;
        }

        .hero-subtitle {
            font-size: 1.02rem;
            line-height: 1.55;
            color: rgba(232, 235, 247, 0.80);
            max-width: 58ch;
            margin: 0;
        }

        .live-pill {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 5px 12px;
            border-radius: 999px;
            background: rgba(39, 251, 107, 0.10);
            border: 1px solid rgba(39, 251, 107, 0.38);
            color: #27FB6B;
            font-size: 0.82rem;
            letter-spacing: 0.03em;
        }

        .live-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #27FB6B;
            animation: pulseGlow 2s infinite;
        }

        .court-svg-wrap {
            display: flex;
            justify-content: center;
            align-items: center;
        }

        .play-route {
            stroke-dasharray: 260;
            stroke-dashoffset: 0;
            animation: playDraw 3.4s ease-in-out infinite;
        }

        .pass-route {
            stroke-dasharray: 6 6;
            animation: passDash 1.4s linear infinite;
        }

        .corner-ring {
            animation: cornerPulse 2.2s ease-in-out infinite;
        }

        /* Auto-fetch loading banner */
        .fetch-loader {
            display: flex;
            align-items: center;
            gap: 14px;
            padding: 16px 20px;
            border-radius: 12px;
            background: linear-gradient(120deg, rgba(16, 20, 17, 0.96), rgba(2, 4, 2, 0.98));
            border: 1px solid rgba(255, 186, 73, 0.45);
            border-left: 4px solid #FC2F00;
            margin: 12px 0;
        }

        .fetch-ball {
            font-size: 1.5rem;
            display: inline-block;
            animation: loadingBounce 0.75s ease-in-out infinite;
        }

        /* Page Header Banner (Subpages) */
        .page-banner {
            position: relative;
            border-radius: 14px;
            padding: 18px 24px;
            margin-bottom: 18px;
            background: linear-gradient(120deg, rgba(16, 20, 17, 0.95), rgba(2, 4, 2, 0.96));
            border: 1px solid rgba(255, 186, 73, 0.28);
            border-left: 4px solid #FC2F00;
            animation: fadeSlideUp 0.4s ease-out both;
        }

        .page-banner h1 {
            margin: 0 0 6px 0 !important;
            font-size: 1.85rem !important;
            color: #E8EBF7 !important;
        }

        .page-banner p {
            margin: 0;
            color: rgba(232, 235, 247, 0.78);
            font-size: 0.95rem;
        }

        /* Scoreboard KPI Metrics */
        div[data-testid="stMetric"] {
            background: linear-gradient(160deg, #101411 0%, #060807 100%);
            border: 1px solid rgba(232, 235, 247, 0.14);
            border-top: 3px solid #FFBA49;
            padding: 14px 16px;
            border-radius: 12px;
            min-height: 112px;
            display: flex;
            flex-direction: column;
            justify-content: center;
            transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
        }

        div[data-testid="stMetric"]:hover {
            transform: translateY(-3px);
            border-color: rgba(255, 186, 73, 0.65);
            box-shadow: 0 10px 24px rgba(255, 186, 73, 0.12);
        }

        div[data-testid="stMetricLabel"] {
            color: rgba(232, 235, 247, 0.72) !important;
            font-size: 0.84rem !important;
        }

        div[data-testid="stMetricValue"] {
            color: #E8EBF7 !important;
            font-weight: 500 !important;
            font-size: 1.48rem !important;
        }

        /* Navigation Feature Cards — uniform height across all 4 columns */
        .nav-card {
            background: linear-gradient(160deg, #101411 0%, #050705 100%);
            border: 1px solid rgba(232, 235, 247, 0.14);
            border-radius: 14px;
            padding: 18px 18px 16px 18px;
            margin-bottom: 12px;
            min-height: 290px;
            height: auto;
            box-sizing: border-box;
            display: flex;
            flex-direction: column;
            justify-content: flex-start;
            transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
        }

        .nav-card:hover {
            transform: translateY(-4px);
            border-color: #FFBA49;
            box-shadow: 0 12px 26px rgba(252, 47, 0, 0.14);
        }

        .nav-card-title {
            font-size: 1.08rem;
            font-weight: 500;
            color: #FFBA49;
            margin-bottom: 6px;
        }

        .nav-card-desc {
            font-size: 0.88rem;
            line-height: 1.45;
            color: rgba(232, 235, 247, 0.78);
            margin-bottom: 0;
        }

        /* Primary & Secondary Buttons */
        button[kind="primary"] {
            background: linear-gradient(135deg, #FC2F00 0%, #D92600 100%) !important;
            border: 1px solid rgba(255, 186, 73, 0.45) !important;
            color: #E8EBF7 !important;
            border-radius: 10px !important;
            font-weight: 500 !important;
            transition: transform 0.18s ease, box-shadow 0.18s ease !important;
        }

        button[kind="primary"]:hover {
            transform: translateY(-2px);
            box-shadow: 0 8px 20px rgba(252, 47, 0, 0.35) !important;
        }

        button[kind="secondary"] {
            background: rgba(255, 186, 73, 0.10) !important;
            border: 1px solid rgba(255, 186, 73, 0.45) !important;
            color: #FFBA49 !important;
            border-radius: 10px !important;
            transition: transform 0.18s ease, background-color 0.18s ease !important;
        }

        button[kind="secondary"]:hover {
            transform: translateY(-2px);
            background: rgba(255, 186, 73, 0.20) !important;
        }

        /* Tabs */
        button[data-baseweb="tab"] {
            font-weight: 400 !important;
            color: rgba(232, 235, 247, 0.72) !important;
            transition: color 0.18s ease !important;
        }

        button[data-baseweb="tab"][aria-selected="true"] {
            color: #FFBA49 !important;
            border-bottom-color: #FC2F00 !important;
        }

        /* Respect reduced motion */
        @media (prefers-reduced-motion: reduce) {
            *, *::before, *::after {
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
            }
        }

        @media (max-width: 900px) {
            .hero-grid {
                grid-template-columns: 1fr;
            }
            .hero-title {
                font-size: 1.75rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_banner(title: str, subtitle: str, badge: str | None = None) -> None:
    """Render a consistent basketball arena header banner for inner pages."""
    badge_html = (
        f'<div class="live-pill" style="margin-bottom:10px;"><span class="live-dot"></span>{badge}</div>'
        if badge
        else ""
    )
    st.markdown(
        f"""
        <div class="page-banner">
            {badge_html}
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_home_hero(season: str, total_shots: int, total_games: int) -> None:
    """Render a basketball Coach's Clipboard (X's & O's) hero section."""
    hero_html = f"""
    <div class="court-hero">
        <div class="hero-grid">
            <div>
                <div class="live-pill">
                    <span class="live-dot"></span>
                    Temporada NBA {season} · {total_shots:,} tiros y {total_games:,} partidos en cancha
                </div>
                <h1 class="hero-title">NBA CourtLens</h1>
                <p class="hero-subtitle">
                    Entrá a la duela con datos reales de la NBA: explorá mapas de tiro interactivos,
                    reviví el pulso jugada a jugada de cada partido, enfrentá estrellas cara a cara y
                    medí la calidad real de cada lanzamiento con modelos de <b>xFG%</b>.
                </p>
            </div>
            <div class="court-svg-wrap">
                <svg viewBox="0 0 320 205" width="100%" style="max-width:340px;" aria-label="Pizarra táctica de entrenador X y O">
                    <defs>
                        <marker id="arrowGold" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
                            <path d="M 0 1 L 10 5 L 0 9 z" fill="#FFBA49"/>
                        </marker>
                        <marker id="arrowGreen" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
                            <path d="M 0 1 L 10 5 L 0 9 z" fill="#27FB6B"/>
                        </marker>
                    </defs>
                    <rect x="6" y="14" width="308" height="185" rx="12" fill="#0B0F0C" stroke="rgba(255,186,73,0.45)" stroke-width="1.6"/>
                    <rect x="122" y="4" width="76" height="16" rx="5" fill="#181F1A" stroke="#FFBA49" stroke-width="1.3"/>
                    <circle cx="160" cy="12" r="2.5" fill="#FFBA49"/>
                    <rect x="20" y="28" width="280" height="160" fill="none" stroke="rgba(232,235,247,0.38)" stroke-width="1.2"/>
                    <rect x="116" y="28" width="88" height="72" fill="rgba(255,186,73,0.09)" stroke="rgba(255,186,73,0.55)" stroke-width="1.2"/>
                    <circle cx="160" cy="100" r="24" fill="none" stroke="rgba(255,186,73,0.45)" stroke-width="1.1" stroke-dasharray="4 4"/>
                    <path d="M 38 28 L 38 78 A 122 108 0 0 0 282 78 L 282 28" fill="none" stroke="rgba(232,235,247,0.55)" stroke-width="1.4"/>
                    <line x1="144" y1="36" x2="176" y2="36" stroke="#E8EBF7" stroke-width="2.2"/>
                    <circle cx="160" cy="43" r="5.5" fill="none" stroke="#FC2F00" stroke-width="2"/>
                    <line x1="138" y1="126" x2="150" y2="112" stroke="#FFBA49" stroke-width="1.8"/>
                    <line x1="144" y1="107" x2="156" y2="117" stroke="#FFBA49" stroke-width="2.2"/>
                    <path d="M 164 166 C 142 150, 126 122, 146 92" fill="none" stroke="#FFBA49" stroke-width="2" marker-end="url(#arrowGold)" class="play-route"/>
                    <path d="M 134 128 Q 146 92 156 64" fill="none" stroke="rgba(232,235,247,0.75)" stroke-width="1.6" marker-end="url(#arrowGold)" class="play-route"/>
                    <path d="M 150 88 L 266 56" fill="none" stroke="#27FB6B" stroke-width="1.9" marker-end="url(#arrowGreen)" class="pass-route"/>
                    <g stroke="#FC2F00" stroke-width="2" stroke-linecap="round">
                        <line x1="154" y1="140" x2="164" y2="150"/><line x1="164" y1="140" x2="154" y2="150"/>
                        <line x1="126" y1="100" x2="136" y2="110"/><line x1="136" y1="100" x2="126" y2="110"/>
                        <line x1="216" y1="74" x2="226" y2="84"/><line x1="226" y1="74" x2="216" y2="84"/>
                        <line x1="76" y1="86" x2="86" y2="96"/><line x1="86" y1="86" x2="76" y2="96"/>
                    </g>
                    <g font-family="Gotham, Montserrat, sans-serif" font-size="9" font-weight="600" text-anchor="middle">
                        <circle cx="166" cy="170" r="8.5" fill="#020402" stroke="#FFBA49" stroke-width="2"/>
                        <text x="166" y="173" fill="#FFBA49">1</text>
                        <circle cx="132" cy="130" r="8.5" fill="#020402" stroke="#E8EBF7" stroke-width="1.8"/>
                        <text x="132" y="133" fill="#E8EBF7">5</text>
                        <circle cx="52" cy="108" r="8.5" fill="#020402" stroke="#E8EBF7" stroke-width="1.8"/>
                        <text x="52" y="111" fill="#E8EBF7">4</text>
                        <circle cx="30" cy="54" r="8.5" fill="#020402" stroke="#E8EBF7" stroke-width="1.8"/>
                        <text x="30" y="57" fill="#E8EBF7">3</text>
                        <circle cx="282" cy="52" r="11" fill="none" stroke="#27FB6B" stroke-width="1.4" class="corner-ring"/>
                        <circle cx="282" cy="52" r="8.5" fill="#27FB6B" stroke="#020402" stroke-width="1.6"/>
                        <text x="282" y="55" fill="#020402">2</text>
                    </g>
                    <text x="28" y="182" fill="rgba(255,186,73,0.78)" font-size="8.5" font-family="Gotham, Montserrat, sans-serif" letter-spacing="1.2">COACH BOARD · HORNS P&amp;R</text>
                </svg>
            </div>
        </div>
    </div>
    """
    st.markdown("\n".join(line.strip() for line in hero_html.splitlines() if line.strip()), unsafe_allow_html=True)


def ensure_db_ready() -> None:
    """Guarantee SQLite tables exist."""
    db.init_db()


@st.cache_data(ttl=300)
def get_db_counts() -> dict[str, int]:
    ensure_db_ready()
    return db.get_db_summary()


@st.cache_data(ttl=300)
def get_available_seasons_in_db() -> list[str]:
    ensure_db_ready()
    df = db.query_df("SELECT DISTINCT season FROM shots UNION SELECT DISTINCT season FROM games ORDER BY season DESC")
    seasons = [str(s) for s in df["season"].dropna().tolist()]
    for s in AVAILABLE_SEASONS:
        if s not in seasons:
            seasons.append(s)
    return seasons


@st.cache_data(ttl=300)
def get_all_players() -> pd.DataFrame:
    ensure_db_ready()
    return db.query_df(
        "SELECT player_id, full_name, is_active FROM players ORDER BY is_active DESC, full_name ASC"
    )


@st.cache_data(ttl=300)
def get_cached_players(season: str) -> pd.DataFrame:
    ensure_db_ready()
    return db.query_df(
        """
        SELECT player_id, player_name, COUNT(*) AS fga
        FROM shots
        WHERE season = ?
        GROUP BY player_id, player_name
        ORDER BY fga DESC
        """,
        (season,),
    )


@st.cache_data(ttl=300)
def get_all_teams() -> pd.DataFrame:
    ensure_db_ready()
    return db.query_df(
        "SELECT team_id, abbreviation, full_name FROM teams ORDER BY full_name ASC"
    )


@st.cache_data(ttl=300)
def load_player_shots(player_id: int, season: str) -> pd.DataFrame:
    df = db.query_df(
        "SELECT * FROM shots WHERE player_id = ? AND season = ?",
        (int(player_id), season),
    )
    return enrich_shots_df(df)


@st.cache_data(ttl=300)
def load_team_shots(team_id: int, season: str) -> pd.DataFrame:
    df = db.query_df(
        "SELECT * FROM shots WHERE team_id = ? AND season = ?",
        (int(team_id), season),
    )
    return enrich_shots_df(df)


@st.cache_data(ttl=300)
def load_all_season_shots(season: str) -> pd.DataFrame:
    df = db.query_df("SELECT * FROM shots WHERE season = ?", (season,))
    return enrich_shots_df(df)


@st.cache_data(ttl=300)
def load_games_list(season: str) -> pd.DataFrame:
    return db.query_df(
        """
        SELECT g.*,
               CASE WHEN EXISTS (
                   SELECT 1 FROM play_by_play p WHERE p.game_id = g.game_id
               ) THEN 1 ELSE 0 END AS has_pbp
        FROM games g
        WHERE g.season = ?
        ORDER BY has_pbp DESC, g.game_date DESC, g.game_id DESC
        """,
        (season,),
    )


@st.cache_data(ttl=300)
def load_game_pbp(game_id: str) -> pd.DataFrame:
    return db.query_df(
        "SELECT * FROM play_by_play WHERE game_id = ? ORDER BY event_num ASC",
        (game_id,),
    )


@st.cache_data(ttl=300)
def load_game_shots(game_id: str) -> pd.DataFrame:
    df = db.query_df("SELECT * FROM shots WHERE game_id = ?", (game_id,))
    return enrich_shots_df(df)


def clear_all_caches() -> None:
    """Clear Streamlit data caches after syncing fresh data into SQLite."""
    st.cache_data.clear()
