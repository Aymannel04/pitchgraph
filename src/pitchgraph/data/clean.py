from __future__ import annotations

import pandas as pd

SHOT_COLUMNS = [
    "fixture_id", "understat_id", "shot_id", "side", "minute", "player_id", "player", "result",
    "x", "y", "understat_xg", "situation", "shot_type", "assisted_by", "last_action",
]
TEXT_COLUMNS = ["side", "player", "result", "situation", "shot_type", "assisted_by", "last_action"]


def _step(log: list[dict], name: str, before: int, after: int, detail: str) -> None:
    log.append({"step": name, "before": before, "after": after, "removed": before - after, "detail": detail})


def clean_shots(raw: pd.DataFrame, max_minute: int, unknown: str) -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    log: list[dict] = []
    df = raw[SHOT_COLUMNS].copy()
    for col in TEXT_COLUMNS:
        df[col] = df[col].astype("string").str.strip().replace("", pd.NA)

    n = len(df)
    df = df.drop_duplicates()
    _step(log, "doublons exacts", n, len(df), "lignes strictement identiques")

    n = len(df)
    df = df.drop_duplicates(subset="shot_id", keep="first")
    _step(log, "doublons shot_id", n, len(df), "un seul enregistrement par identifiant de tir")

    for col in ["fixture_id", "understat_id", "shot_id", "player_id", "minute"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in ["x", "y", "understat_xg"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)

    n = len(df)
    required = ["fixture_id", "shot_id", "player_id", "minute", "x", "y", "understat_xg", "side", "result", "situation", "shot_type"]
    df = df.dropna(subset=required)
    _step(log, "champs obligatoires manquants", n, len(df), ", ".join(required))

    n = len(df)
    valid = (
        df["x"].between(0, 1) & df["y"].between(0, 1) & df["understat_xg"].between(0, 1)
        & df["minute"].between(0, max_minute) & df["side"].isin(["h", "a"])
    )
    df = df[valid]
    _step(log, "valeurs incohérentes", n, len(df), f"x, y, xG dans [0, 1], minute dans [0, {max_minute}], side dans {{h, a}}")

    df = df.astype({"fixture_id": "int64", "understat_id": "int64", "shot_id": "int64", "player_id": "int64", "minute": "int64"})
    df["has_assist"] = df["assisted_by"].notna()
    # assisted_by manquant = tir sans passeur (information réelle, on garde NaN) ; last_action manquant -> catégorie dédiée.
    df["last_action"] = df["last_action"].fillna(unknown)

    # Les buts contre son camp ne sont pas des tirs (xG nul, position près du propre but) : exclus du modèle,
    # mais renvoyés à part pour reconstituer le score dans features/context.py.
    own_goals = df[df["result"] == "OwnGoal"].copy()
    shots = df[df["result"] != "OwnGoal"].copy()
    _step(log, "buts contre son camp", len(df), len(shots), "séparés : pas des tirs, conservés pour reconstituer le score")
    shots["is_goal"] = (shots["result"] == "Goal").astype(int)
    return shots.reset_index(drop=True), own_goals.reset_index(drop=True), log


def clean_fixtures(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw[["fixture_id", "understat_id", "date", "home", "away", "score", "home_xg", "away_xg"]].copy()
    df = df.drop_duplicates(subset="fixture_id")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    goals = df["score"].str.split("-", expand=True)
    df["home_goals"] = pd.to_numeric(goals[0], errors="coerce").astype("Int64")
    df["away_goals"] = pd.to_numeric(goals[1], errors="coerce").astype("Int64")
    df["home"] = df["home"].str.strip()
    df["away"] = df["away"].str.strip()
    return df.reset_index(drop=True)


def clean_players(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw[["player_id", "player", "club", "position", "appearances", "minutes", "goals", "assists", "shots", "xg", "xa"]].copy()
    df = df.drop_duplicates(subset="player_id")
    df["player"] = df["player"].str.strip()
    df["clubs"] = df["club"].fillna("").str.split(",").apply(lambda v: [c.strip() for c in v if c.strip()])
    df["n_clubs"] = df["clubs"].str.len()
    return df.reset_index(drop=True)
