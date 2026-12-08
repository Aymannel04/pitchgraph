"""Socle C3 : configuration, chargements en cache et présentation commune."""

import joblib
import pandas as pd
import streamlit as st

from pitchgraph.config import load_config


@st.cache_resource
def get_cfg():
    return load_config()


@st.cache_data
def _read_shots(path, modified):
    # Le mtime invalide le cache lorsqu'un CSV est régénéré.
    return pd.read_csv(path)


def load_shots() -> pd.DataFrame:
    cfg = get_cfg()
    key = "course_file" if cfg["mode"] == "course" else "full_file"
    path = cfg.file("processed", key)
    if not path.is_file():
        st.warning("Les données ne sont pas encore disponibles sur cette machine.")
        st.code("python -m pitchgraph.pipeline", language="powershell")
        st.stop()
    return _read_shots(str(path), path.stat().st_mtime_ns)


@st.cache_resource
def _read_model(path, modified):
    return joblib.load(path)


def load_model():
    cfg = get_cfg()
    path = cfg.file("models", "best_model")
    if not path.is_file():
        st.warning("Le modèle doit être entraîné sur cette machine avant d'estimer un tir.")
        st.code("python -m pitchgraph.models.train", language="powershell")
        st.stop()
    return _read_model(str(path), path.stat().st_mtime_ns)


def page_header(title: str, subtitle: str) -> None:
    cfg = get_cfg()
    st.set_page_config(page_title=f"{title} · {cfg['app']['title']}", page_icon="⚽", layout="wide")
    st.caption(f"PITCHGRAPH / FOOTBALL COGNITIVE ANALYTICS · {cfg['source']['season_label']}")
    st.title(title)
    st.markdown(subtitle)
    st.sidebar.title("⚽ PitchGraph")
    st.sidebar.caption(f"Premier League {cfg['source']['season_label']} · mode {cfg['mode']}")
    st.sidebar.info("Le modèle reproduit le xG d’Understat. Il ne prédit pas directement si le tir finit en but.")


def metrics(df):
    """Indicateurs descriptifs du périmètre actuellement affiché."""
    columns = st.columns(5)
    values = [len(df), df.player_id.nunique(), df.fixture_id.nunique(), f"{df.understat_xg.mean():.3f}",
              f"{df.understat_xg.sum():.2f}"]
    for col, label, value in zip(columns, ["Tirs", "Tireurs", "Matchs", "xG moyen / tir", "xG cumulé"], values):
        col.metric(label, value)


def shot_filters(df, key):
    teams = st.sidebar.multiselect("Équipes", sorted(df.team.unique()), key=f"{key}_teams")
    subset = df[df.team.isin(teams)] if teams else df
    player_options = sorted(subset.player.unique())
    player_key = f"{key}_players"
    # Une équipe différente peut rendre une ancienne sélection de joueur impossible.
    if player_key in st.session_state:
        st.session_state[player_key] = [p for p in st.session_state[player_key] if p in player_options]
    players = st.sidebar.multiselect("Joueurs", player_options, key=player_key)
    if players:
        subset = subset[subset.player.isin(players)]
    situations = st.sidebar.multiselect("Situations", sorted(df.situation.unique()), key=f"{key}_situations")
    if situations:
        subset = subset[subset.situation.isin(situations)]
    st.caption("Filtres : une sélection vide conserve toutes les valeurs.")
    if subset.empty:
        st.info("Aucun tir ne correspond à cette combinaison de filtres. Modifiez les sélections à gauche.")
        st.stop()
    return subset
