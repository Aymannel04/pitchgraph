"""Contrat C1 : tables du graphe issues des données réelles, sans serveur."""

import re
import unicodedata

import pandas as pd

from pitchgraph.config import Config
from pitchgraph.data.clean import clean_fixtures, clean_players

SHOT_COLUMNS = ["shot_id", "minute", "half", "x", "y", "distance", "angle_deg", "understat_xg", "result",
                "is_goal", "shot_type", "last_action", "game_state"]
MATCH_COLUMNS = ["fixture_id", "date", "home", "away", "home_goals", "away_goals", "score", "home_xg", "away_xg"]


def team_id(name):
    """Clé stable, indépendante de l'ordre des lignes ; collisions contrôlées ensuite."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def _integer(series, name):
    numbers = pd.to_numeric(series, errors="raise")
    if numbers.isna().any() or (numbers % 1 != 0).any():
        raise ValueError(f"Identifiant absent ou non entier : {name}")
    return numbers.astype("int64")


def build_graph_tables(cfg: Config) -> dict[str, pd.DataFrame]:
    """Charge l'échantillon et les annuaires nettoyés, puis produit exactement C1."""
    key = "course_file" if cfg["mode"] == "course" else "full_file"
    path = cfg.file("processed", key)
    if not path.is_file():
        raise FileNotFoundError(f"{path} absent : lancer python -m pitchgraph.pipeline")
    shots = pd.read_csv(path)
    raw = cfg.path("raw")
    fixtures = clean_fixtures(pd.read_csv(raw / cfg["graph"]["fixtures_file"]))
    players = clean_players(pd.read_csv(raw / cfg["graph"]["players_file"]))
    return tables_from_frames(shots, fixtures, players, cfg["cleaning"]["unknown_label"])


def tables_from_frames(shots, fixtures, players, unknown) -> dict[str, pd.DataFrame]:
    """Transformation pure : métadonnées déjà nettoyées par les fonctions de Phase A."""
    shots = shots.loc[shots["result"] != "OwnGoal"].copy()
    if shots.empty:
        raise ValueError("Aucun tir exploitable pour construire le graphe")
    for col in ("shot_id", "fixture_id", "player_id"):
        shots[col] = _integer(shots[col], col)
    if shots["shot_id"].duplicated().any():
        raise ValueError("shot_id dupliqué")
    selected = fixtures[fixtures["fixture_id"].isin(shots["fixture_id"])].copy()
    if selected["fixture_id"].duplicated().any() or set(selected["fixture_id"]) != set(shots["fixture_id"]):
        raise ValueError("Match manquant ou dupliqué dans fixtures")
    if selected[MATCH_COLUMNS].isna().any().any():
        raise ValueError("Métadonnées de match incomplètes")

    # Vérification de l'équipe historique, avant toute agrégation de joueurs transférés.
    check = shots.merge(selected[["fixture_id", "home", "away"]], on="fixture_id", validate="many_to_one")
    expected = check["home"].where(check["side"].eq("h"), check["away"])
    if not check["side"].isin(["h", "a"]).all() or not check["team"].eq(expected).all():
        raise ValueError("Équipe du tir incohérente avec le match et side")

    team_names = sorted(set(selected["home"]) | set(selected["away"]))
    teams = pd.DataFrame({"team_id": [team_id(n) for n in team_names], "name": team_names})
    if teams["team_id"].eq("").any() or teams["team_id"].duplicated().any():
        raise ValueError("Collision de clés d'équipe après normalisation")
    team_ids = dict(zip(teams["name"], teams["team_id"]))

    assists = shots[shots["assister_id"].notna()].copy()
    assists["assister_id"] = _integer(assists["assister_id"], "assister_id")
    identities = pd.concat([
        shots[["player_id", "player"]],
        assists[["assister_id", "assisted_by"]].rename(columns={"assister_id": "player_id", "assisted_by": "player"}),
    ], ignore_index=True)
    ids = sorted(set(identities["player_id"]))
    directory = players.set_index("player_id")
    if not directory.index.is_unique:
        raise ValueError("player_id dupliqué dans l'annuaire")
    fallback = identities.dropna(subset=["player"]).drop_duplicates("player_id").set_index("player_id")["player"]
    player_nodes = directory.reindex(ids)[["player", "position"]].copy()
    player_nodes["player"] = player_nodes["player"].fillna(fallback).fillna(unknown)
    player_nodes["position"] = player_nodes["position"].replace(r"^\s*$", pd.NA, regex=True).fillna(unknown)
    player_nodes = player_nodes.rename(columns={"player": "name"}).rename_axis("player_id").reset_index()

    shots["team_id"] = shots["team"].map(team_ids)
    assists["team_id"] = assists["team"].map(team_ids)
    contributions = pd.concat([
        shots[["player_id", "team_id"]].assign(n_shots=1, n_assists=0),
        assists[["assister_id", "team_id"]].rename(columns={"assister_id": "player_id"}).assign(n_shots=0, n_assists=1),
    ], ignore_index=True)
    plays_for = contributions.groupby(["player_id", "team_id"], as_index=False)[["n_shots", "n_assists"]].sum()
    participates = []
    for side, name_col, goals_col in (("h", "home", "home_goals"), ("a", "away", "away_goals")):
        part = selected[["fixture_id", name_col, goals_col]].rename(columns={goals_col: "goals"})
        part["team_id"] = part[name_col].map(team_ids)
        part["side"] = side
        participates.append(part[["team_id", "fixture_id", "side", "goals"]])

    duos = assists.groupby(["assister_id", "player_id"], as_index=False).agg(n=("shot_id", "size"), xg=("understat_xg", "sum"))
    duos = duos.rename(columns={"player_id": "shooter_id"})
    zones = shots[["zone", "zone_3"]].drop_duplicates().rename(columns={"zone": "name"})
    if zones["name"].isna().any() or zones["name"].duplicated().any():
        raise ValueError("Zone absente ou associée à plusieurs zone_3")
    tables = {
        "players": player_nodes, "teams": teams, "matches": selected[MATCH_COLUMNS],
        "shots": shots[SHOT_COLUMNS], "situations": shots[["situation"]].drop_duplicates().rename(columns={"situation": "name"}),
        "zones": zones, "plays_for": plays_for,
        "participates_in": pd.concat(participates, ignore_index=True),
        "takes_shot": shots[["player_id", "shot_id"]],
        "assists": assists[["assister_id", "shot_id"]].rename(columns={"assister_id": "player_id"}),
        "occurs_in": shots[["shot_id", "fixture_id"]],
        "has_situation": shots[["shot_id", "situation"]], "located_in": shots[["shot_id", "zone"]],
        "assisted_to": duos,
    }
    # Les tables ont un ordre stable, sans modifier les arrondis des valeurs de xG.
    return {name: frame.sort_values(list(frame.columns[:2]), kind="stable").reset_index(drop=True) for name, frame in tables.items()}
