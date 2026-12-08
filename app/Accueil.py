import streamlit as st
from common import get_cfg, load_shots, metrics, page_header

page_header("Le jeu, éclairé par les données.", "Explorez les occasions de Premier League, leur qualité et les joueurs qui les créent.")
cfg = get_cfg()
shots = load_shots()
metrics(shots)
st.divider()
left, right = st.columns(2)
with left:
    st.subheader("01 · Dashboard")
    st.write("Retrouvez les indicateurs clés, les joueurs au xG cumulé le plus élevé et les profils des équipes.")
    st.subheader("02 · Shot Analysis")
    st.write("Filtrez les tirs par joueur, équipe et situation, puis comparez leur position et leur dangerosité.")
with right:
    st.subheader("03 · xG Prediction")
    st.write("Décrivez un tir et consultez son xG estimé, sa géométrie et la carte de chaleur du modèle.")
    st.subheader("04 · Knowledge Graph")
    st.write("Explorez les relations entre joueurs et occasions et posez huit questions au graphe Neo4j ou NetworkX.")
st.divider()
with st.expander("Comprendre les données et le xG", expanded=True):
    st.subheader("Une occasion, une mesure de qualité")
    st.write("Le xG d’Understat représente une estimation de la probabilité de but d’une occasion. Un xG de 0,20 signifie environ deux buts pour dix tirs comparables, pas une certitude sur un tir donné.")
    st.subheader("Un échantillon, des limites")
    st.write("Les matchs sont sélectionnés entiers avec une graine fixe. Les équipes n’ont pas toutes le même nombre de matchs : les comparaisons collectives sont donc aussi présentées par match.")
st.divider()
st.caption("Données Understat distribuées par xGTables · ESI Rabat · Cognitive Computing et Graphes de Connaissances")
st.caption("Utilisez la navigation latérale pour ouvrir les pages.")
