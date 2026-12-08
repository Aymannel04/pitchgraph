import copy
import warnings

import plotly.express as px
import streamlit as st
from common import get_cfg, load_shots, page_header
from neo4j.exceptions import Neo4jError, ServiceUnavailable

from pitchgraph.graph.service import QUERY_NAMES, available_backend, player_network, run_query
from pitchgraph.graph.visualize import network_html

page_header("Knowledge Graph", "Reliez les joueurs à leurs occasions et interrogez les contributions aux tirs.")
cfg = copy.deepcopy(get_cfg())
df = load_shots()
choice = st.sidebar.selectbox("Source du graphe", ["auto", "networkx", "neo4j"],
                              format_func=lambda v: {"auto": "Automatique", "networkx": "NetworkX local", "neo4j": "Neo4j local"}[v],
                              key="graph_source")
cfg.data["graph"]["backend"] = choice
try:
    with warnings.catch_warnings(record=True):
        backend = available_backend(cfg)
except (ServiceUnavailable, Neo4jError, OSError):
    st.error("Neo4j n’est pas joignable. Démarrez la base ou choisissez NetworkX local.")
    st.stop()
st.caption(f"Source active : {backend}. Le graphe représente la dernière passe avant un tir, pas toutes les passes du match.")
if choice == "auto" and backend == "networkx":
    st.info("Neo4j est indisponible : l’exploration utilise automatiquement le graphe NetworkX local.")
labels = {
    "q1_top_shooters": "Joueurs avec le plus de tirs", "q2_top_xg": "Joueurs au xG cumulé le plus élevé",
    "q3_top_assisters": "Passeurs impliqués dans les tirs", "q4_team_xg_mean": "Qualité moyenne des tirs par équipe",
    "q5_dangerous_zones": "Zones les plus dangereuses", "b1_duos": "Duos passeur–tireur",
    "b2_over_under": "Buts moins xG", "b3_team_situation": "Profils par situation",
}
name = st.selectbox("Question à explorer", QUERY_NAMES, format_func=labels.get, key="graph_query")
try:
    result = run_query(name, cfg, backend=backend)
except (ServiceUnavailable, Neo4jError, OSError, RuntimeError, ValueError):
    st.error("Le graphe n’est pas prêt. Vérifiez les données locales et l’import Neo4j, ou choisissez NetworkX.")
    st.code("python -m pitchgraph.graph.import_neo4j", language="powershell")
    st.stop()
st.dataframe(result.round(3), hide_index=True)
if not result.empty:
    charts = {
        "q1_top_shooters": ("player", "shots"), "q2_top_xg": ("player", "xg_total"),
        "q3_top_assisters": ("player", "assists"), "q4_team_xg_mean": ("team", "xg_mean"),
        "q5_dangerous_zones": ("zone", "xg_mean"), "b2_over_under": ("player", "goals_minus_xg"),
    }
    if name in charts:
        category, value = charts[name]
        st.plotly_chart(px.bar(result, x=category, y=value, color_discrete_sequence=["#176B45"]), width="stretch")
    elif name == "b1_duos":
        plot = result.assign(duo=result.assister + " → " + result.shooter)
        st.plotly_chart(px.bar(plot, x="duo", y="xg", color_discrete_sequence=["#176B45"]), width="stretch")
    else:
        st.plotly_chart(px.bar(result, x="team", y="shots", color="situation", barmode="stack"), width="stretch")
st.caption("Les chiffres portent sur l’échantillon du cours. ASSISTS compte les dernières passes avant des tirs, même sans but.")
st.divider()
st.subheader("Autour d’un joueur")
team = st.selectbox("Équipe à explorer", ["Toutes les équipes", *sorted(df.team.unique())], key="graph_team")
subset = df if team == "Toutes les équipes" else df[df.team == team]
names = sorted(set(subset.player.dropna()) | set(subset.assisted_by.dropna()))
example = cfg["graph"]["example_player"]
player = st.selectbox("Joueur à explorer", names, index=names.index(example) if example in names else 0, key="graph_player")
st.caption("Le choix de l’équipe aide à trouver le joueur. Son réseau conserve ses contributions dans tout l’échantillon, y compris après un transfert.")
if st.button("Afficher les relations"):
    try:
        nodes, edges = player_network(cfg, player, backend=backend)
        if nodes.empty:
            st.info("Ce joueur n’a pas de relation dans le graphe sélectionné.")
        else:
            st.iframe(network_html(nodes, edges), height=cfg["app"]["graph_embed_height"], alt="Relations du joueur sélectionné")
            st.caption(f"{len(nodes)} nœuds affichés · vue limitée à {cfg['graph']['viz_max_nodes']} nœuds pour la lisibilité.")
    except (ServiceUnavailable, Neo4jError, OSError, RuntimeError, ValueError):
        st.error("Le sous-graphe n’a pas pu être chargé. Vérifiez la source sélectionnée.")
