import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from common import get_cfg, load_model, load_shots, page_header

from pitchgraph.analysis.pitch import draw_half_pitch
from pitchgraph.models.predict import build_shot_row, interpret_xg, predict_xg, xg_grid

page_header("xG Prediction", "Décrivez une occasion pour estimer le xG qu’Understat lui attribuerait.")
cfg = get_cfg()
df = load_shots()
model = load_model()
defaults = cfg["app"]["shot_defaults"]


def category(label, column):
    options = sorted(df[column].unique())
    default = cfg["app"]["category_defaults"][column]
    return st.selectbox(label, options, index=options.index(default) if default in options else 0)


with st.form("shot_prediction"):
    left, right = st.columns(2)
    with left:
        x = st.slider("Position vers le but · x", 0., 1., float(defaults["x"]), step=.01)
        y = st.slider("Position latérale · y", 0., 1., float(defaults["y"]), step=.01)
        st.caption("x = 1 : ligne du but attaqué · y = 0,5 : axe du but.")
        minute = st.number_input("Minute", 0, cfg["cleaning"]["max_minute"], int(defaults["minute"]))
    with right:
        situation = category("Situation", "situation")
        shot_type = category("Partie du corps", "shot_type")
        last_action = category("Action précédente", "last_action")
        score_diff = st.number_input("Écart au score avant le tir", value=int(defaults["score_diff"]), step=1)
        home = st.checkbox("À domicile", value=bool(defaults["is_home"]))
    submitted = st.form_submit_button("Estimer cette occasion")
if submitted:
    row = build_shot_row(cfg, x, y, minute, situation, shot_type, last_action, score_diff, int(home))
    value = predict_xg(model, row)
    st.metric("xG estimé", f"{value:.3f}")
    st.write(interpret_xg(value, cfg))
    cols = st.columns(3)
    cols[0].metric("Distance au but", f"{row.distance.iloc[0]:.1f} m")
    cols[1].metric("Angle de vue du but", f"{np.degrees(row.angle.iloc[0]):.1f}°")
    cols[2].metric("Zone", row.zone.iloc[0])
    st.caption("Cette valeur mesure la qualité estimée de l’occasion ; elle ne garantit pas l’issue du tir.")
st.divider()
st.subheader("Où le modèle voit-il les meilleures occasions ?")
st.caption("La carte reprend la situation, la partie du corps et l’action précédente sélectionnées. Minute, écart au score et domicile sont fixes, comme indiqué ci-dessous.")
if st.button("Calculer la carte de chaleur"):
    with st.spinner("Calcul de la grille…"):
        grid = xg_grid(model, cfg, situation, shot_type, last_action)
    pivot = grid.pivot(index="depth_m", columns="lateral_m", values="xg")
    fig, ax = plt.subplots(figsize=(9, 7))
    image = ax.pcolormesh(pivot.columns, pivot.index, pivot.values, shading="auto", cmap="YlGn", vmin=0, vmax=1)
    draw_half_pitch(ax, cfg["pitch"], background="none")
    fig.colorbar(image, ax=ax, label="xG estimé par le modèle")
    st.pyplot(fig)
    plt.close(fig)
    st.caption(f"Contexte fixe de la carte : minute {defaults['minute']}, écart {defaults['score_diff']}, domicile {defaults['is_home']}.")
