"""Page 5: System Architecture & Data Pipeline — How NBA CourtLens works under the hood."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app.ui_helpers import apply_custom_css, get_db_counts, render_page_banner  # noqa: E402
from src.config import DB_PATH, MODEL_PATH  # noqa: E402

st.set_page_config(page_title="Arquitectura · NBA CourtLens", page_icon="⚙️", layout="wide")
apply_custom_css()

render_page_banner(
    "⚙️ Cómo Funciona el Sistema",
    "Arquitectura técnica, flujo de datos desde NBA Stats, esquema SQLite, sistema de coordenadas de la cancha y pipeline de Machine Learning (xFG%).",
    badge="ARCHITECTURE & PIPELINE",
)

# --- 1. End-to-End 5-Stage Pipeline ---
st.markdown("### 🔄 Flujo de Datos (End-to-End Pipeline)")
st.markdown(
    """
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:12px;margin:10px 0 22px 0;">
        <div class="nav-card" style="height:auto;min-height:150px;cursor:default;">
            <span class="nav-tag" style="color:#FC2F00;">ETAPA 1 · FUENTE</span>
            <h4 style="margin:6px 0;">🌐 NBA Stats API</h4>
            <p style="font-size:0.84rem;color:rgba(232,235,247,0.78);margin:0;">
                Consultas en vivo con <code>nba_api</code>: <code>ShotChartDetail</code>, <code>PlayByPlayV3</code> y <code>LeagueGameFinder</code>.
            </p>
        </div>
        <div class="nav-card" style="height:auto;min-height:150px;cursor:default;">
            <span class="nav-tag" style="color:#FFBA49;">ETAPA 2 · INGESTA</span>
            <h4 style="margin:6px 0;">🛡️ ETL Resiliente</h4>
            <p style="font-size:0.84rem;color:rgba(232,235,247,0.78);margin:0;">
                Reintentos automáticos con <em>backoff</em>, normalización de relojes y control de duplicados en <code>sync_log</code>.
            </p>
        </div>
        <div class="nav-card" style="height:auto;min-height:150px;cursor:default;">
            <span class="nav-tag" style="color:#27FB6B;">ETAPA 3 · CACHÉ</span>
            <h4 style="margin:6px 0;">🗄️ SQLite Local</h4>
            <p style="font-size:0.84rem;color:rgba(232,235,247,0.78);margin:0;">
                Almacenamiento relacional en disco con <code>UPSERT</code>. Cada entidad se descarga una sola vez y luego responde en milisegundos.
            </p>
        </div>
        <div class="nav-card" style="height:auto;min-height:150px;cursor:default;">
            <span class="nav-tag" style="color:#FFBA49;">ETAPA 4 · ANALÍTICA</span>
            <h4 style="margin:6px 0;">🧠 Pandas &amp; ML</h4>
            <p style="font-size:0.84rem;color:rgba(232,235,247,0.78);margin:0;">
                Cálculo de <code>eFG%</code>, <code>PPS</code>, <em>Clutch</em>, parciales PBP y modelos <code>scikit-learn</code> de <code>xFG%</code>.
            </p>
        </div>
        <div class="nav-card" style="height:auto;min-height:150px;cursor:default;">
            <span class="nav-tag" style="color:#27FB6B;">ETAPA 5 · SALIDA</span>
            <h4 style="margin:6px 0;">📊 UI &amp; PDF</h4>
            <p style="font-size:0.84rem;color:rgba(232,235,247,0.78);margin:0;">
                Cancha vectorial en Plotly, dashboards interactivos en Streamlit y exportación de planillas PDF/CSV.
            </p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- 2. Live DB Telemetry + Schema ---
st.markdown("### 🗄️ Base de Datos Local y Estrategia de Caché")
counts = get_db_counts()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Equipos indexados", f"{counts.get('teams', 0):,}")
c2.metric("Jugadores en catálogo", f"{counts.get('players', 0):,}")
c3.metric("Tiros en caché", f"{counts.get('shots', 0):,}")
c4.metric("Eventos Play-by-Play", f"{counts.get('play_by_play', 0):,}")

col_schema, col_sync = st.columns([1.35, 1.0])
with col_schema:
    schema_df = pd.DataFrame(
        [
            {"Tabla": "teams", "Clave Primaria": "team_id", "Contenido": "30 franquicias NBA (abreviatura, ciudad, conferencia)."},
            {"Tabla": "players", "Clave Primaria": "player_id", "Contenido": "Catálogo completo de jugadores activos e históricos."},
            {"Tabla": "games", "Clave Primaria": "game_id", "Contenido": "Calendario de partidos por temporada, rival (matchup) y resultado."},
            {"Tabla": "shots", "Clave Primaria": "(game_id, game_event_id)", "Contenido": "Coordenadas (loc_x, loc_y), zona, distancia, tipo de tiro, vtm/htm y acierto."},
            {"Tabla": "play_by_play", "Clave Primaria": "(game_id, event_num)", "Contenido": "Secuencia jugada a jugada con reloj, marcador y margen en vivo."},
            {"Tabla": "sync_log", "Clave Primaria": "(entity_type, entity_id, season)", "Contenido": "Registro de qué jugadores/equipos/partidos ya fueron sincronizados."},
        ]
    )
    st.dataframe(schema_df, width="stretch", hide_index=True)

with col_sync:
    st.markdown(
        """
        <div class="nav-card" style="height:auto;min-height:245px;cursor:default;">
            <span class="nav-tag" style="color:#FFBA49;">⚡ AUTO-FETCH &amp; CACHÉ</span>
            <h4 style="margin:6px 0 8px 0;">¿Cómo evita bloqueos de la API?</h4>
            <ul style="font-size:0.86rem;color:rgba(232,235,247,0.82);padding-left:18px;margin:0;line-height:1.6;">
                <li><strong>Descarga bajo demanda:</strong> al elegir un jugador o equipo en <em>Mapa de Tiros</em>, el sistema consulta <code>SQLite</code> primero.</li>
                <li><strong>Sincronización automática:</strong> si no existe registro en <code>sync_log</code>, dispara el ETL con animación de carga y guarda los tiros localmente.</li>
                <li><strong>Caché en memoria:</strong> Streamlit usa <code>@st.cache_data</code> (TTL 5 min) para que cambiar filtros sea instantáneo.</li>
                <li><strong>Ordenamiento PBP:</strong> <code>PlayByPlayV3</code> se ordena por <code>(period, seconds_elapsed, event_num)</code> para evitar saltos en el Lead Tracker.</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("---")

# --- 3. NBA Coordinate System ---
st.markdown("### 📐 Sistema de Coordenadas de la Cancha NBA")
col_coord_txt, col_coord_box = st.columns([1.2, 1.0])

with col_coord_txt:
    st.markdown(
        """
        Cada lanzamiento registrado por NBA Stats viene con un par de coordenadas espaciales **`(LOC_X, LOC_Y)`**
        medidas en **décimas de pie** (`10 unidades = 1 pie ≈ 30.48 cm`):

        - **Origen `(0, 0)`**: centro exacto del aro.
        - **Eje X (`LOC_X`)**: va de **`-250`** (lateral izquierdo) a **`+250`** (lateral derecho), cubriendo los `50 pies` de ancho reglamentarios.
        - **Eje Y (`LOC_Y`)**: va desde **`-47.5`** (línea de fondo, `4.75 pies` detrás del centro del aro) hasta **`+422.5`** (línea de media cancha, `47 pies` desde el fondo).
        - **Arco de 3 puntos**: radio de **`237.5`** unidades (`23.75 pies`) en la zona frontal y líneas rectas en las esquinas a **`±220`** unidades (`22 pies`).
        - **Pintura (Key)**: rectángulo de `160` unidades de ancho (`[-80, +80]`) por `190` de profundidad (`[-47.5, 142.5]`).
        """
    )

with col_coord_box:
    st.markdown(
        """
        <div class="nav-card" style="height:auto;cursor:default;">
            <span class="nav-tag" style="color:#27FB6B;">GEOMETRÍA DERIVADA</span>
            <h4 style="margin:6px 0 8px 0;">Variables calculadas en tiempo real</h4>
            <p style="font-size:0.86rem;color:rgba(232,235,247,0.82);margin-bottom:8px;">
                A partir de <code>(loc_x, loc_y)</code> y el reloj del cuarto, el módulo <code>src/analytics/metrics.py</code> enriquece cada tiro con:
            </p>
            <ul style="font-size:0.84rem;color:rgba(232,235,247,0.82);padding-left:18px;margin:0;line-height:1.6;">
                <li><code>shot_angle</code>: ángulo respecto al aro vía <code>atan2(loc_x, loc_y)</code>.</li>
                <li><code>distance_calc</code>: distancia euclidiana exacta en pies.</li>
                <li><code>is_corner_3</code>: bandera geométrica para triples de esquina (<code>|x| ≥ 220</code> y <code>y ≤ 92.5</code>).</li>
                <li><code>is_clutch</code>: <code>period ≥ 4</code> y últimos 5 minutos del reloj.</li>
                <li><code>action_category</code>: agrupa ~50 etiquetas de jugada en 7 familias limpias (Layup, Dunk, Pull-Up, Step-Back, Floater, Catch &amp; Shoot, Hook).</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("---")

# --- 4. Machine Learning Pipeline (xFG%) & PDF Engine ---
st.markdown("### 🤖 Pipeline de Machine Learning (`xFG%`) y Motor de Reportes")
col_ml, col_pdf = st.columns(2)

with col_ml:
    model_status = "✅ Entrenado y listo" if MODEL_PATH.exists() else "⚠️ Pendiente de entrenamiento"
    st.markdown(
        f"""
        <div class="nav-card" style="height:auto;min-height:260px;cursor:default;">
            <span class="nav-tag" style="color:#FFBA49;">SCIKIT-LEARN · {model_status}</span>
            <h4 style="margin:6px 0 8px 0;">Expected Field Goal % (xFG%)</h4>
            <p style="font-size:0.85rem;color:rgba(232,235,247,0.82);margin-bottom:8px;">
                El modelo predice la probabilidad <code>P(convertir)</code> de un tiro usando únicamente su contexto espacial y táctico (sin saber quién lanza):
            </p>
            <ul style="font-size:0.84rem;color:rgba(232,235,247,0.82);padding-left:18px;margin:0;line-height:1.58;">
                <li><strong>Features numéricas:</strong> distancia, ángulo, <code>loc_x</code>, <code>loc_y</code>, período, segundos restantes, <code>is_3pt</code>, <code>is_clutch</code>, <code>is_corner_3</code>.</li>
                <li><strong>Features categóricas:</strong> <code>action_category</code> y <code>shot_zone_basic</code> (codificadas con <code>OneHotEncoder</code>).</li>
                <li><strong>Modelos comparados:</strong> <code>LogisticRegression</code> (alta calibración) y <code>RandomForestClassifier</code> (interacciones no lineales).</li>
                <li><strong>Validación:</strong> <em>5-Fold Stratified Cross-Validation</em> evaluando <code>ROC-AUC</code>, <code>Log-Loss</code> y <code>Brier Score</code>.</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col_pdf:
    st.markdown(
        f"""
        <div class="nav-card" style="height:auto;min-height:260px;cursor:default;">
            <span class="nav-tag" style="color:#27FB6B;">EXPORTACIÓN · FPDF2 + MATPLOTLIB</span>
            <h4 style="margin:6px 0 8px 0;">Generación de Planillas PDF y CSV</h4>
            <p style="font-size:0.85rem;color:rgba(232,235,247,0.82);margin-bottom:8px;">
                Desde la pantalla de inicio podés exportar cualquier jugador o equipo cacheado sin dependencias externas de navegador:
            </p>
            <ul style="font-size:0.84rem;color:rgba(232,235,247,0.82);padding-left:18px;margin:0;line-height:1.58;">
                <li><strong>Render vectorial en memoria:</strong> <code>matplotlib (Agg)</code> dibuja la cancha reglamentaria y los tiros como PNG a 180 DPI.</li>
                <li><strong>Maquetado A4 en <code>fpdf2</code>:</strong> portada con KPIs, cancha centrada, tabla de eficiencia por zona y log de tiros con fecha, rival (<code>VTM @ HTM</code>) y resultado.</li>
                <li><strong>Normalización Unicode:</strong> convierte caracteres como <em>Jokić</em> o <em>Dončić</em> de forma segura para fuentes PDF estándar.</li>
                <li><strong>CSV UTF-8-SIG:</strong> listo para abrir directamente en Excel o Google Sheets sin romper acentos.</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.caption(f"Base de datos activa: `{DB_PATH.name}` · Artefacto ML: `{MODEL_PATH.name}`")
