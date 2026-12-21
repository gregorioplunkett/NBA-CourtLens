"""Page 6: User Guide & Basketball Metrics Glossary — How to read every chart and metric."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app.ui_helpers import apply_custom_css, render_page_banner  # noqa: E402

st.set_page_config(page_title="Guía de Uso · NBA CourtLens", page_icon="📖", layout="wide")
apply_custom_css()

render_page_banner(
    "📖 Guía de Uso y Métricas",
    "Manual práctico para sacarle el máximo provecho a cada módulo del dashboard y entender cómo leer todas las métricas y gráficos de básquet.",
    badge="USER GUIDE & GLOSSARY",
)

tab_modules, tab_metrics, tab_playbooks = st.tabs(
    ["🗺️ Cómo usar cada módulo", "📐 Glosario de métricas", "🎯 Casos prácticos de scouting"]
)

# =====================================================================
# TAB 1: MODULE-BY-MODULE GUIDE
# =====================================================================
with tab_modules:
    st.markdown("### Recorrido por los módulos de NBA CourtLens")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            """
            <div class="nav-card" style="height:auto;min-height:220px;cursor:default;">
                <span class="nav-tag" style="color:#FFBA49;">PÁGINA PRINCIPAL · HUB</span>
                <h4 style="margin:6px 0 8px 0;">🏠 Inicio &amp; Exportación de Planillas</h4>
                <ul style="font-size:0.86rem;color:rgba(232,235,247,0.82);padding-left:18px;margin:0;line-height:1.6;">
                    <li>Muestra el estado de tu base local (jugadores, equipos, tiros y partidos PBP).</li>
                    <li>En el panel <strong>Sincronizar y Exportar</strong> podés elegir cualquier jugador o equipo, guardarlo en SQLite y descargar su <strong>planilla PDF</strong> (con cancha, zonas, rival y log de tiros) o <strong>CSV</strong>.</li>
                    <li>En el caso de equipos, el sistema trae el partido más reciente e indica explícitamente el cruce (<code>VTM @ HTM</code>) en el reporte.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """
            <div class="nav-card" style="height:auto;min-height:220px;cursor:default;">
                <span class="nav-tag" style="color:#27FB6B;">MÓDULO 01 · SHOT CHART</span>
                <h4 style="margin:6px 0 8px 0;">🏀 Mapa de Tiros (Auto-Fetch)</h4>
                <ul style="font-size:0.86rem;color:rgba(232,235,247,0.82);padding-left:18px;margin:0;line-height:1.6;">
                    <li><strong>Descarga automática:</strong> seleccioná cualquier jugador o equipo en la barra lateral; si aún no está en caché, se descarga solo con una animación de carga.</li>
                    <li><strong>Modo Puntos:</strong> círculos <span style="color:#27FB6B;">verdes</span> = convertidos, cruces <span style="color:#FC2F00;">rojas</span> = fallados. Pasá el mouse para ver jugada, reloj y distancia.</li>
                    <li><strong>Mapa de Calor (KDE):</strong> resalta dónde concentra el volumen de tiro.</li>
                    <li><strong>Zonas vs Liga:</strong> compara el <code>FG%</code> del jugador en cada zona contra el promedio de la muestra (<span style="color:#27FB6B;">verde</span> = sobre promedio, <span style="color:#FC2F00;">rojo</span> = debajo).</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    c3, c4 = st.columns(2)
    with c3:
        st.markdown(
            """
            <div class="nav-card" style="height:auto;min-height:220px;cursor:default;">
                <span class="nav-tag" style="color:#FC2F00;">MÓDULO 02 · PLAY-BY-PLAY</span>
                <h4 style="margin:6px 0 8px 0;">⏱️ Centro de Partido</h4>
                <ul style="font-size:0.86rem;color:rgba(232,235,247,0.82);padding-left:18px;margin:0;line-height:1.6;">
                    <li><strong>Lead Tracker:</strong> línea de tiempo de la diferencia de puntos (<code>Local - Visitante</code>). Por encima de 0 gana el local; por debajo gana la visita.</li>
                    <li><strong>Scoring Runs (Parciales):</strong> detecta rachas anotadoras consecutivas (ej. <code>12-2</code> en 2:30 min) que definen el momentum del partido.</li>
                    <li><strong>Resumen por Cuarto y Clutch:</strong> desglosa anotación por período y filtra automáticamente los últimos 5 minutos apretados.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            """
            <div class="nav-card" style="height:auto;min-height:220px;cursor:default;">
                <span class="nav-tag" style="color:#FFBA49;">MÓDULO 03 &amp; 04 · COMPARE &amp; ML</span>
                <h4 style="margin:6px 0 8px 0;">⚔️ Duelo Cara a Cara &amp; 🤖 Laboratorio xFG%</h4>
                <ul style="font-size:0.86rem;color:rgba(232,235,247,0.82);padding-left:18px;margin:0;line-height:1.6;">
                    <li><strong>Duelo Cara a Cara:</strong> enfrentá dos jugadores lado a lado en la misma escala de cancha, compará su perfil de tiro (aro, media distancia, triples) y la diferencia de <code>eFG%</code> por zona.</li>
                    <li><strong>Curva de Calibración:</strong> verifica si las probabilidades predichas (<code>xFG%</code>) coinciden con el acierto real; cuanto más cerca de la diagonal punteada, mejor calibrado está el modelo.</li>
                    <li><strong>Simulador xFG%:</strong> mové distancia, ángulo, tipo de jugada y clutch para ver cómo cambia la probabilidad esperada de convertir.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.info(
        "💡 **Tip de lectura de colores en toda la app:** "
        "**Verde (`#27FB6B`)** siempre indica acierto, ventaja o eficiencia por encima del promedio; "
        "**Rojo (`#FC2F00`)** indica fallo, desventaja o eficiencia por debajo; "
        "**Dorado (`#FFBA49`)** destaca líneas de cancha, promedios y controles activos."
    )

# =====================================================================
# TAB 2: BASKETBALL METRICS GLOSSARY
# =====================================================================
with tab_metrics:
    st.markdown("### Glosario de Métricas de Tiro, Ritmo y Shot Quality")

    glossary = pd.DataFrame(
        [
            {
                "Métrica": "FG% (Field Goal %)",
                "Fórmula / Definición": "FGM / FGA",
                "Cómo interpretarla": "Porcentaje bruto de tiros de campo convertidos. Útil como referencia básica, pero no distingue entre tiros de 2 y de 3 puntos.",
                "Referencia NBA": "~47% liga · >52% élite interior",
            },
            {
                "Métrica": "eFG% (Effective FG%)",
                "Fórmula / Definición": "(FGM + 0.5 × 3PM) / FGA",
                "Cómo interpretarla": "Ajusta el FG% dando un 50% más de valor a los triples. Permite comparar justamente a un tirador perimetral con un pívot.",
                "Referencia NBA": "~54% liga · >58% élite",
            },
            {
                "Métrica": "PPS (Puntos por Tiro)",
                "Fórmula / Definición": "Puntos de campo / FGA (= 2 × eFG%)",
                "Cómo interpretarla": "Cuántos puntos produce en promedio cada intento desde una zona o para un jugador. Facilita evaluar decisiones ofensivas.",
                "Referencia NBA": "~1.08 liga · >1.20 muy eficiente",
            },
            {
                "Métrica": "3PA Rate / Rim Rate",
                "Fórmula / Definición": "Intentos de 3PT (o Aro) / FGA totales",
                "Cómo interpretarla": "Mide el perfil de selección de tiro (Shot Diet). Las ofensivas modernas maximizan tiros en el aro y triples de esquina.",
                "Referencia NBA": "~39% 3PA Rate promedio",
            },
            {
                "Métrica": "Clutch Time",
                "Fórmula / Definición": "Q4 u OT · ≤ 5:00 en reloj · margen ≤ 5 pts",
                "Cómo interpretarla": "Mide el rendimiento bajo máxima presión de cierre de partido, cuando las defensas ajustan y baja el ritmo.",
                "Referencia NBA": "Muestra pequeña; mirar volumen + eFG%",
            },
            {
                "Métrica": "xFG% (Expected FG%)",
                "Fórmula / Definición": "P(convertir | ubicación, jugada, contexto)",
                "Cómo interpretarla": "Probabilidad esperada de acierto según el modelo ML. Un xFG% alto indica buena selección de tiros (tiros fáciles/abiertos).",
                "Referencia NBA": "Layup ~62% · Triple esquina ~39% · Mid-range ~41%",
            },
            {
                "Métrica": "SMOE (Shot Making Over Expected)",
                "Fórmula / Definición": "FG% real − xFG% esperado",
                "Cómo interpretarla": "Separa la dificultad del tiro del talento de definición. Positivo (+): convierte tiros difíciles por encima de lo esperado.",
                "Referencia NBA": "> +2.0% es shot-making élite",
            },
            {
                "Métrica": "ROC-AUC & Brier Score",
                "Fórmula / Definición": "Métricas de validación del modelo ML",
                "Cómo interpretarla": "ROC-AUC mide capacidad de separar tiros fáciles de difíciles (0.50 azar, ~0.64 sólido sin tracking de defensores). Brier mide error probabilístico (menor es mejor).",
                "Referencia NBA": "Brier ~0.23 en datos públicos",
            },
        ]
    )
    for row in glossary.itertuples(index=False):
        card_html = f"""
        <div class="nav-card" style="min-height:auto;height:auto;cursor:default;margin-bottom:10px;padding:14px 18px;">
            <div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px;">
                <span style="font-size:1.0rem;font-weight:500;color:#FFBA49;">{row.Métrica}</span>
                <code style="font-size:0.82rem;color:#27FB6B;">{row._1}</code>
            </div>
            <p style="font-size:0.87rem;color:rgba(232,235,247,0.86);margin:6px 0 4px 0;line-height:1.5;">{row._2}</p>
            <div style="font-size:0.79rem;color:rgba(255,186,73,0.82);">Referencia NBA: {row._3}</div>
        </div>
        """
        st.markdown("\n".join(line.strip() for line in card_html.splitlines() if line.strip()), unsafe_allow_html=True)

# =====================================================================
# TAB 3: PRACTICAL SCOUTING PLAYBOOKS
# =====================================================================
with tab_playbooks:
    st.markdown("### 3 Preguntas Reales de Scouting (y cómo responderlas en 1 minuto)")

    st.markdown(
        """
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin-top:8px;">
            <div class="nav-card" style="height:auto;cursor:default;">
                <span class="nav-tag" style="color:#27FB6B;">PLAYBOOK 01 · EFICIENCIA</span>
                <h4 style="margin:6px 0 8px 0;">¿Tira bien o solo toma tiros fáciles?</h4>
                <ol style="font-size:0.85rem;color:rgba(232,235,247,0.82);padding-left:18px;margin:0;line-height:1.6;">
                    <li>Andá a <strong>Laboratorio xFG%</strong>.</li>
                    <li>Mirá la tabla de <strong>SMOE</strong>: compará su <code>xFG%</code> (calidad de selección) con su <code>FG%</code> real.</li>
                    <li>Si <code>xFG%</code> es bajo pero <code>SMOE &gt; +2%</code>, es un creador capaz de meter tiros difíciles (<em>tough shot maker</em>).</li>
                </ol>
            </div>
            <div class="nav-card" style="height:auto;cursor:default;">
                <span class="nav-tag" style="color:#FFBA49;">PLAYBOOK 02 · DEFENSA</span>
                <h4 style="margin:6px 0 8px 0;">¿De qué zona hay que sacarlo?</h4>
                <ol style="font-size:0.85rem;color:rgba(232,235,247,0.82);padding-left:18px;margin:0;line-height:1.6;">
                    <li>Abrí <strong>Mapa de Tiros</strong> y elegí el jugador.</li>
                    <li>Activá el modo <strong>Zonas vs Liga</strong> y revisá la tabla de <code>PPS</code> y <code>Share</code>.</li>
                    <li>Las zonas con alto volumen y color <span style="color:#27FB6B;">verde</span> son sus <em>hot spots</em> prioritarios para negar en defensa.</li>
                </ol>
            </div>
            <div class="nav-card" style="height:auto;cursor:default;">
                <span class="nav-tag" style="color:#FC2F00;">PLAYBOOK 03 · PARTIDO</span>
                <h4 style="margin:6px 0 8px 0;">¿En qué momento se quebró el partido?</h4>
                <ol style="font-size:0.85rem;color:rgba(232,235,247,0.82);padding-left:18px;margin:0;line-height:1.6;">
                    <li>Entrá en <strong>Centro de Partido</strong> y elegí el encuentro.</li>
                    <li>Ubicá el pico o quiebre más pronunciado en el <strong>Lead Tracker</strong>.</li>
                    <li>Cruzalo con la tabla de <strong>Scoring Runs</strong> y filtrá ese cuarto en el registro jugada a jugada para ver qué quinteto o racha cambió la historia.</li>
                </ol>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
