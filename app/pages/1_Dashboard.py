import plotly.express as px
import streamlit as st
from common import get_cfg, load_shots, metrics, page_header, shot_filters

from pitchgraph.analysis.eda import summarize, team_table

page_header("Dashboard", "Du volume à la qualité : une vue d’ensemble des occasions de l’échantillon.")
cfg = get_cfg()
df = shot_filters(load_shots(), "dashboard")
metrics(df)
st.divider()
players = summarize(df, "player", cfg["eda"]["big_chance_xg"]).sort_values("xg_total", ascending=False)
top = players.head(cfg["eda"]["top_n"]).reset_index()
left, right = st.columns([3, 2])
with left:
    st.subheader("Joueurs · xG cumulé")
    fig = px.bar(top.sort_values("xg_total"), x="xg_total", y="player", orientation="h",
                 labels={"xg_total": "xG cumulé", "player": "Joueur"}, color_discrete_sequence=["#176B45"])
    st.plotly_chart(fig, width="stretch")
with right:
    st.subheader("Classement des joueurs")
    st.dataframe(top[["player", "shots", "xg_total", "goals", "goals_minus_xg"]].rename(columns={
        "player": "Joueur", "shots": "Tirs", "xg_total": "xG cumulé", "goals": "Buts", "goals_minus_xg": "Buts − xG"
    }).round(3), hide_index=True)
st.subheader("Équipes · qualité et fréquence")
teams = team_table(df, cfg["eda"]["big_chance_xg"]).reset_index()
fig = px.bar(teams, x="team", y="xg_per_match", color="xg_mean", color_continuous_scale="Greens",
             labels={"team": "Équipe", "xg_per_match": "xG par match", "xg_mean": "xG moyen / tir"},
             hover_data=["matches", "shots_per_match"])
st.plotly_chart(fig, width="stretch")
st.caption("Les totaux dépendent du nombre de matchs sélectionnés. Le xG par match et le xG moyen par tir décrivent deux dimensions différentes.")
st.dataframe(teams[["team", "matches", "shots", "shots_per_match", "xg_per_match", "xg_mean"]].round(3), hide_index=True)
