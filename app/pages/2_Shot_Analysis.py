import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import plotly.express as px
import streamlit as st
from common import get_cfg, load_shots, metrics, page_header, shot_filters

from pitchgraph.analysis.eda import shot_map_figure, situational_tables, spatial_tables

page_header("Shot Analysis", "Où les occasions se créent-elles ? Explorez la position, la situation et la qualité des tirs.")
cfg = get_cfg()
df = shot_filters(load_shots(), "analysis")
metrics(df)
left, right = st.columns([3, 2])
with left:
    st.subheader("Carte des tirs")
    fig = shot_map_figure(df, cfg["pitch"])
    st.pyplot(fig)
    plt.close(fig)
    st.caption("Taille et couleur : xG Understat · Étoile rouge : but. Terrain affiché dans le repère des features.")
    beyond = int((df.dist_x > cfg["pitch"]["length_m"] / 2).sum())
    if beyond:
        st.caption(f"{beyond} tir(s) au-delà de la moitié offensive restent inclus dans les tableaux mais hors du terrain affiché.")
with right:
    st.subheader("Situations de jeu")
    situations = situational_tables(df, cfg["eda"]["big_chance_xg"])["situation"].reset_index()
    fig = px.bar(situations, x="situation", y="shots", color="xg_mean", color_continuous_scale="Greens",
                 labels={"situation": "Situation", "shots": "Tirs", "xg_mean": "xG moyen"})
    st.plotly_chart(fig, width="stretch")
    st.dataframe(situations[["situation", "shots", "xg_mean", "goals"]].round(3), hide_index=True)
st.subheader("Comparaison des zones")
zones = spatial_tables(df, cfg["eda"]["big_chance_xg"])["zone"].dropna(subset=["shots"]).reset_index()
fig = px.bar(zones, x="zone", y="xg_mean", color_discrete_sequence=["#176B45"],
             hover_data=["shots", "goals"], labels={"zone": "Zone", "xg_mean": "xG moyen / tir"})
st.plotly_chart(fig, width="stretch")
st.dataframe(zones[["zone", "shots", "xg_total", "xg_mean", "goals"]].round(3), hide_index=True)
with st.expander("Consulter les tirs du périmètre"):
    st.dataframe(df[["player", "team", "match", "minute", "situation", "shot_type", "zone", "distance", "understat_xg", "result"]],
                 hide_index=True)
