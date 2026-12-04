from __future__ import annotations

import numpy as np
import pandas as pd


def attach_matches(shots: pd.DataFrame, fixtures: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    cols = ["fixture_id", "date", "home", "away", "home_goals", "away_goals"]
    df = shots.merge(fixtures[cols], on="fixture_id", how="left", validate="many_to_one", indicator=True)
    unmatched = int((df["_merge"] != "both").sum())
    df = df[df["_merge"] == "both"].drop(columns="_merge")
    # Il n'y a pas de colonne équipe dans shots.csv : on la déduit du match et de side (h = domicile, a = extérieur).
    home = df["side"] == "h"
    df["team"] = np.where(home, df["home"], df["away"])
    df["opponent"] = np.where(home, df["away"], df["home"])
    df["is_home"] = home.astype(int)
    df["match"] = df["home"] + " - " + df["away"]
    return df.drop(columns=["home", "away", "home_goals", "away_goals"]), {"shots_without_match": unmatched}


# assisted_by contient un NOM, pas un identifiant : on construit un annuaire (équipe, nom) -> player_id,
# d'abord depuis les tirs, puis depuis players.csv (joueurs transférés inclus), avec repli sur les noms uniques.
def player_directory(shots_with_team: pd.DataFrame, players: pd.DataFrame) -> tuple[dict, dict]:
    by_team: dict[tuple[str, str], int] = {}
    for (team, name), pid in shots_with_team.groupby(["team", "player"])["player_id"].first().items():
        by_team[(team, name)] = int(pid)
    for row in players.itertuples(index=False):
        for club in row.clubs:
            by_team.setdefault((club, row.player), int(row.player_id))
    counts = players["player"].value_counts()
    unique_names = players[players["player"].isin(counts[counts == 1].index)]
    by_name = dict(zip(unique_names["player"], unique_names["player_id"].astype(int)))
    return by_team, by_name


def resolve_assisters(df: pd.DataFrame, by_team: dict, by_name: dict) -> tuple[pd.DataFrame, dict]:
    def lookup(team: str, name) -> float:
        if pd.isna(name):
            return np.nan
        if (team, name) in by_team:
            return by_team[(team, name)]
        return by_name.get(name, np.nan)

    df = df.copy()
    df["assister_id"] = [lookup(t, n) for t, n in zip(df["team"], df["assisted_by"])]
    df["assister_id"] = df["assister_id"].astype("Int64")
    unresolved = df[df["assisted_by"].notna() & df["assister_id"].isna()]
    info = {
        "assists_total": int(df["assisted_by"].notna().sum()),
        "assists_resolved": int(df["assister_id"].notna().sum()),
        "assists_unresolved_names": sorted(unresolved["assisted_by"].dropna().unique().tolist()),
    }
    return df, info


# Contrôle de cohérence : le score reconstitué à partir des tirs (buts + buts contre son camp) doit égaler fixtures.csv.
def score_check(shots: pd.DataFrame, own_goals: pd.DataFrame, fixtures: pd.DataFrame) -> float:
    goals = shots[shots["result"] == "Goal"].groupby(["fixture_id", "side"]).size().unstack(fill_value=0)
    og = own_goals.groupby(["fixture_id", "side"]).size().unstack(fill_value=0)
    goals = goals.reindex(index=fixtures["fixture_id"], columns=["h", "a"], fill_value=0)
    og = og.reindex(index=fixtures["fixture_id"], columns=["h", "a"], fill_value=0)
    home = (goals["h"] + og["a"]).to_numpy()
    away = (goals["a"] + og["h"]).to_numpy()
    ok = (home == fixtures["home_goals"].to_numpy()) & (away == fixtures["away_goals"].to_numpy())
    return float(ok.mean())
