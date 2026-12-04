from __future__ import annotations

import numpy as np
import pandas as pd

MINUTE_BINS = [-1, 15, 30, 45, 60, 75, 90, 200]
MINUTE_LABELS = ["0-15", "16-30", "31-45", "46-60", "61-75", "76-90", "90+"]


def game_state(shots: pd.DataFrame, own_goals: pd.DataFrame) -> pd.DataFrame:
    # Score au moment de chaque tir : information connue AVANT le tir, donc utilisable par le modèle sans fuite.
    # On fusionne tirs et buts contre son camp pour rejouer chaque match dans l'ordre chronologique.
    events = pd.concat(
        [
            shots[["fixture_id", "shot_id", "minute", "side", "result"]].assign(is_event_shot=True),
            own_goals[["fixture_id", "shot_id", "minute", "side", "result"]].assign(is_event_shot=False),
        ],
        ignore_index=True,
    ).sort_values(["fixture_id", "minute", "shot_id"], kind="mergesort")

    # Convention vérifiée sur les données : un OwnGoal porte le side de l'équipe du joueur fautif, il compte donc pour l'adversaire.
    home_goal = ((events["result"] == "Goal") & (events["side"] == "h")) | ((events["result"] == "OwnGoal") & (events["side"] == "a"))
    away_goal = ((events["result"] == "Goal") & (events["side"] == "a")) | ((events["result"] == "OwnGoal") & (events["side"] == "h"))
    # cumsum - valeur courante = buts marqués strictement AVANT l'événement (le but du tir lui-même n'est pas compté).
    events["home_before"] = home_goal.astype(int).groupby(events["fixture_id"]).cumsum() - home_goal.astype(int)
    events["away_before"] = away_goal.astype(int).groupby(events["fixture_id"]).cumsum() - away_goal.astype(int)

    state = events[events["is_event_shot"]][["shot_id", "home_before", "away_before"]]
    df = shots.merge(state, on="shot_id", how="left", validate="one_to_one")
    home = df["side"] == "h"
    df["team_goals_before"] = np.where(home, df["home_before"], df["away_before"]).astype(int)
    df["opp_goals_before"] = np.where(home, df["away_before"], df["home_before"]).astype(int)
    df["score_diff"] = df["team_goals_before"] - df["opp_goals_before"]
    df["game_state"] = np.select([df["score_diff"] > 0, df["score_diff"] < 0], ["leading", "trailing"], default="drawing")
    return df.drop(columns=["home_before", "away_before"])


def add_time(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["half"] = np.where(df["minute"] <= 45, 1, 2)
    df["minute_bucket"] = pd.cut(df["minute"], bins=MINUTE_BINS, labels=MINUTE_LABELS).astype(str)
    return df
