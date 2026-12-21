"""Page 4: Shot Quality & Expected FG% (xFG%) Modeling Lab."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import plotly.graph_objects as go
import streamlit as st

from app.ui_helpers import (
    apply_custom_css,
    get_available_seasons_in_db,
    load_all_season_shots,
    render_page_banner,
)
from src.analytics.xfg_model import (
    compute_shot_quality_leaderboard,
    load_model_bundle,
    save_model_bundle,
    score_shots_xfg,
    train_xfg_models,
)

st.set_page_config(page_title="Laboratorio xFG% | NBA CourtLens", page_icon="🧠", layout="wide")
apply_custom_css()

render_page_banner(
    title="🧠 Laboratorio de Calidad de Tiro (xFG%)",
    subtitle="Entrená y compará Regresión Logística vs. Random Forest para estimar la probabilidad esperada de acierto (xFG%) y descubrir quién convierte los tiros más difíciles.",
    badge="Machine Learning · Shot Quality",
)

seasons = get_available_seasons_in_db()
c_s, c_m, c_btn = st.columns([1.2, 1.2, 1.0])
season = c_s.selectbox("Temporada de Entrenamiento", seasons, index=0)
model_choice = c_m.radio(
    "Modelo para Scoring",
    ["random_forest", "logit"],
    format_func=lambda m: "Random Forest" if m == "random_forest" else "Regresión Logística",
    horizontal=True,
)
retrain = c_btn.button("Entrenar / Re-entrenar", type="primary", width="stretch")

shots_df = load_all_season_shots(season)
if len(shots_df) < 40:
    st.warning("Se necesitan al menos 40 tiros cacheados en SQLite para entrenar los modelos de xFG%.")
    st.stop()

bundle = load_model_bundle()
if bundle is None or retrain:
    with st.spinner(f"Entrenando y validando modelos xFG% sobre {len(shots_df):,} tiros..."):
        bundle = train_xfg_models(shots_df, cv_splits=5)
        save_model_bundle(bundle)
        st.success(f"Modelos entrenados sobre {bundle.n_samples:,} tiros y guardados en disco.")

st.subheader("Rendimiento en Validación Cruzada (5-Fold Stratified CV)")
metrics_df = bundle.metrics_comparison.copy()
m_cols = st.columns(4)
best_row = metrics_df.sort_values("roc_auc", ascending=False).iloc[0]
m_cols[0].metric("Mejor Modelo (AUC)", str(best_row["model"]))
m_cols[1].metric("ROC-AUC", f"{best_row['roc_auc']:.3f}")
m_cols[2].metric("Log-Loss", f"{best_row['log_loss']:.3f}")
m_cols[3].metric("Brier Score", f"{best_row['brier_score']:.3f}")

st.dataframe(
    metrics_df.style.format(
        {"roc_auc": "{:.4f}", "log_loss": "{:.4f}", "brier_score": "{:.4f}", "accuracy": "{:.2%}"}
    ),
    width="stretch",
    hide_index=True,
)

c_cal, c_interp = st.columns([1.0, 1.15], gap="large")

with c_cal:
    cal_fig = go.Figure()
    cal_fig.add_trace(
        go.Scatter(
            x=[0, 1],
            y=[0, 1],
            mode="lines",
            name="Calibración Ideal",
            line=dict(color="rgba(232,235,247,0.4)", dash="dash"),
        )
    )
    for m_name, color in [("Logistic Regression", "#27FB6B"), ("Random Forest", "#FFBA49")]:
        sub_cal = bundle.calibration_df[bundle.calibration_df["model"] == m_name]
        cal_fig.add_trace(
            go.Scatter(
                x=sub_cal["mean_pred"],
                y=sub_cal["actual_fg"],
                mode="lines+markers",
                name=m_name,
                line=dict(color=color, width=2.6),
                marker=dict(size=8, color=color, line=dict(color="#020402", width=1)),
            )
        )
    cal_fig.update_layout(
        title=dict(text="Curva de Calibración (xFG% vs FG%)", font=dict(size=15, color="#E8EBF7")),
        xaxis=dict(title="xFG% Predicho", tickformat=".0%", gridcolor="rgba(232,235,247,0.08)"),
        yaxis=dict(title="FG% Real", tickformat=".0%", gridcolor="rgba(232,235,247,0.08)"),
        plot_bgcolor="#090C0A",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Gotham, Montserrat, sans-serif", color="#E8EBF7"),
        height=410,
        margin=dict(l=20, r=20, t=50, b=64),
        legend=dict(orientation="h", yanchor="top", y=-0.20, xanchor="center", x=0.5),
    )
    st.plotly_chart(cal_fig, use_container_width=True)

with c_interp:
    tab_imp, tab_coef = st.tabs(["🌲 Importancia (Random Forest)", "📐 Coeficientes (Reg. Logística)"])
    with tab_imp:
        top_imp = bundle.feature_importance.head(12).iloc[::-1]
        imp_fig = go.Figure(
            go.Bar(
                x=top_imp["importance"],
                y=top_imp["feature"],
                orientation="h",
                marker_color="#FFBA49",
            )
        )
        imp_fig.update_layout(
            title=dict(text="Top 12 Variables Predictoras (Random Forest)", font=dict(size=15, color="#E8EBF7")),
            xaxis=dict(title="Importancia", gridcolor="rgba(232,235,247,0.08)"),
            yaxis=dict(automargin=True),
            plot_bgcolor="#090C0A",
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Gotham, Montserrat, sans-serif", color="#E8EBF7"),
            height=360,
            margin=dict(l=20, r=20, t=48, b=20),
        )
        st.plotly_chart(imp_fig, use_container_width=True)

    with tab_coef:
        top_coef = bundle.logit_coefficients.head(12).iloc[::-1]
        colors = ["#27FB6B" if c >= 0 else "#FC2F00" for c in top_coef["coefficient"]]
        coef_fig = go.Figure(
            go.Bar(
                x=top_coef["coefficient"],
                y=top_coef["feature"],
                orientation="h",
                marker_color=colors,
            )
        )
        coef_fig.update_layout(
            title=dict(text="Mayores Coeficientes Log-Odds (Regresión Logística)", font=dict(size=15, color="#E8EBF7")),
            xaxis=dict(title="Coeficiente (Log-Odds)", gridcolor="rgba(232,235,247,0.08)"),
            yaxis=dict(automargin=True),
            plot_bgcolor="#090C0A",
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Gotham, Montserrat, sans-serif", color="#E8EBF7"),
            height=360,
            margin=dict(l=20, r=20, t=48, b=20),
        )
        st.plotly_chart(coef_fig, use_container_width=True)

st.divider()
st.subheader("Ranking Shot Making Over Expected (SMOE = FG% − xFG%)")
min_fga = st.slider("Mínimo de intentos (FGA)", 10, 200, 30, step=10)
scored = score_shots_xfg(bundle, shots_df, model_choice=model_choice)
leaderboard = compute_shot_quality_leaderboard(scored, min_fga=min_fga)

if leaderboard.empty:
    st.info("Ningún jugador supera el mínimo de intentos seleccionado.")
else:
    disp = leaderboard.copy()
    disp["FG%"] = (disp["fg_pct"] * 100).map("{:.1f}%".format)
    disp["xFG%"] = (disp["xfg_pct"] * 100).map("{:.1f}%".format)
    disp["SMOE (FG% - xFG%)"] = (disp["smoe"] * 100).map("{:+.1f}%".format)
    disp["PPS"] = disp["pps"].map("{:.2f}".format)
    disp["xPPS"] = disp["xpps"].map("{:.2f}".format)
    disp["Pts s/ Esp."] = disp["points_over_expected"].map("{:+.1f}".format)
    disp["Dist. Prom."] = disp["avg_distance"].map("{:.1f} ft".format)
    st.dataframe(
        disp.rename(columns={"player_name": "Jugador", "fga": "FGA", "fgm": "FGM"})[
            ["Jugador", "FGM", "FGA", "FG%", "xFG%", "SMOE (FG% - xFG%)", "PPS", "xPPS", "Pts s/ Esp.", "Dist. Prom."]
        ],
        width="stretch",
        hide_index=True,
    )
