# 🏀 NBA CourtLens — Dashboard de Shot Charts, Play-by-Play y xFG%

Plataforma interactiva de analítica avanzada de la NBA desarrollada en Python con **Streamlit**, **Plotly**, **SQLite**, **`nba_api`**, **scikit-learn**, **fpdf2** y **Matplotlib**. Diseñada con arquitectura modular, caché local inteligente y estética de estadio de básquet.

Link de deploy: https://nbacourtlens.streamlit.app/ (Debido a limitaciones de la api NBA, en este links solo funciona el sistema con datos cacheados, corriendo local no hay limitaciones).

## Funcionalidades principales

- **🏠 Centro de Control y Exportación de Planillas (`Home`)**: Pizarra táctica de entrenador animada (*Horns P&R*), resumen en vivo de la base local, sincronización a demanda con NBA Stats y descarga de **planillas de tiros en PDF** (KPIs, mapa de cancha, desglose por zona, rival/partido y registro de lanzamientos) y **CSV** listo para Excel.
- **🎯 Mapa de Tiros (`Shot Chart` con Auto-Fetch)**: Media cancha NBA vectorial interactiva con puntos (convertidos/fallados), mapas de calor de densidad 2D (KDE) y eficiencia por zona vs. promedio. Si elegís un jugador o equipo que todavía no está cacheado, se descarga automáticamente con animación de carga. Incluye filtros por cuarto, *Clutch Time* (Q4/OT ≤ 5:00), valor del tiro (2PT/3PT), tipo de jugada, zona y distancia.
- **⏱️ Centro de Partido (`Play-by-Play`)**: *Lead Tracker* minuto a minuto (evolución de la ventaja), parciales por cuarto, detección automática de rachas anotadoras (*Scoring Runs*), mapa de tiros sincronizado del partido y registro filtrable jugada a jugada.
- **⚔️ Duelo Cara a Cara (`Head-to-Head`)**: Comparación lado a lado de dos jugadores o equipos sobre la misma escala de cancha, deltas de `FG%`, `eFG%` y `PPS`, y barras comparativas por zona.
- **🧠 Laboratorio de Shot Quality (`xFG%`)**: Modelos de **Regresión Logística** y **Random Forest** validados por *5-Fold Stratified Cross-Validation* para predecir la probabilidad esperada de acierto (`xFG%`), con curva de calibración, importancia de variables, coeficientes log-odds, simulador interactivo y ranking de *Shot Making Over Expected* (`SMOE = FG% - xFG%`).
- **⚙️ Arquitectura y 📖 Guía de Uso**: Dos páginas dedicadas dentro de la app que explican el funcionamiento interno (pipeline ETL, SQLite, coordenadas NBA y ML) y un manual práctico con glosario de métricas y casos de scouting.

## Arquitectura

```text
nba_api (NBA Stats) ──▶ ETL Resiliente (reintentos + sync_log) ──▶ Caché SQLite
                                                                        │
UI Streamlit Multipage + PDF ◀── Cancha Vectorial Plotly & PBP ◀── Analítica & ML (xFG%)
```

## Estructura del proyecto

```text
├── app/
│   ├── main.py                  # Inicio, pizarra táctica, sync y descarga PDF/CSV
│   ├── ui_helpers.py            # Tema visual, animaciones CSS y cargadores cacheados
│   └── pages/
│       ├── 1_Shot_Chart.py      # Mapa de Tiros interactivo con auto-fetch
│       ├── 2_Play_by_Play.py    # Centro de Partido, Lead Tracker y rachas
│       ├── 3_Head_to_Head.py    # Duelo Cara a Cara entre jugadores o equipos
│       ├── 4_Shot_Quality.py    # Laboratorio xFG%, calibración y ranking SMOE
│       ├── 5_Arquitectura.py    # Cómo funciona el sistema por detrás
│       └── 6_Guia_de_Uso.py     # Guía de uso por módulo y glosario de métricas
├── src/
│   ├── config.py                # Rutas, temporada activa y jugadores destacados
│   ├── data/
│   │   ├── db.py                # Esquema SQLite normalizado y consultas
│   │   ├── nba_client.py        # Cliente nba_api (ShotChartDetail, PlayByPlayV3, LeagueGameFinder)
│   │   └── etl.py               # Orquestación cache-first con control de sincronización
│   ├── analytics/
│   │   ├── metrics.py           # FG%, 3P%, eFG%, PPS, zonas, distancias y Clutch
│   │   ├── pbp_metrics.py       # Cambios de liderazgo, parciales por cuarto y runs
│   │   └── xfg_model.py         # Pipeline scikit-learn de Regresión Logística y Random Forest
│   └── viz/
│       ├── court.py             # Geometría vectorial reglamentaria de media cancha NBA
│       ├── shot_charts.py       # Scatter, mapa de calor, zonas y comparativas
│       ├── pbp_charts.py        # Lead Tracker y anotación por cuarto
│       └── report_pdf.py        # Generación de reportes PDF (fpdf2 + Matplotlib) y CSV
├── scripts/
│   ├── seed_data.py             # Script CLI para poblar SQLite con datos reales de la temporada
│   └── train_xfg.py             # Script CLI para entrenar y evaluar los modelos xFG%
└── tests/
    ├── test_metrics.py
    ├── test_report_pdf.py
    └── test_xfg_model.py
```

## Puesta en marcha rápida

```bash
# 1. Crear y activar el entorno virtual
python3 -m venv .venv
source .venv/bin/activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Poblar SQLite con la temporada vigente, estrellas destacadas y partidos PBP
python scripts/seed_data.py --games 3

# 4. Entrenar los modelos de calidad de tiro (xFG%)
python scripts/train_xfg.py

# 5. Iniciar el dashboard en Streamlit
streamlit run app/main.py
```

## Ejecutar tests

```bash
pytest -v
```
