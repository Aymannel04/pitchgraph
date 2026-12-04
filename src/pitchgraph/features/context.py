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
    ).sort_values(["fixture_id", "shot_id"], kind="mergesort")
    # Ordre chronologique = ordre des shot_id, PAS des minutes. Vérifié sur les données : Understat note le temps
    # additionnel de 1re mi-temps 46, 47… (45+1, 45+2…), qui se mélange avec le début de la 2e mi-temps.
    # Trier par minute plaçait par exemple un but de la 2e mi-temps (48e) avant un but du temps additionnel (45+5, noté 50).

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


def infer_half(df: pd.DataFrame) -> np.ndarray:
    """Mi-temps de chaque tir, en tenant compte du temps additionnel de 1re mi-temps.

    Règle de base : minute <= 45 -> 1re mi-temps, sinon 2e. Problème : un tir à 45+3 est noté 48.
    Indice fiable : dans l'ordre des shot_id (chronologique), la minute « recule » au début de la
    2e mi-temps (ex. 50 puis 46). Quand ce recul existe, tout tir noté > 45 AVANT le recul est en 1re
    mi-temps. Sans recul visible (aucun tir au début de la 2e mi-temps plus tôt que le dernier tir
    du temps additionnel), le cas reste ambigu et la règle de base s'applique.
    """
    order = df.sort_values(["fixture_id", "shot_id"], kind="mergesort")
    fixture = order["fixture_id"]
    previous_max = order.groupby(fixture)["minute"].cummax().groupby(fixture).shift()
    # Recul : la minute redescend alors qu'on a déjà dépassé la 45e -> début de la 2e mi-temps.
    drop = (order["minute"] < previous_max) & (previous_max > 45)
    after_drop = drop.astype(int).groupby(fixture).cummax().astype(bool)
    has_drop = drop.groupby(fixture).transform("any")
    half = np.where(order["minute"] <= 45, 1, 2)
    half = np.where(has_drop & ~after_drop & (order["minute"] > 45), 1, half)
    return pd.Series(half, index=order.index).reindex(df.index).to_numpy()


def add_time(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["half"] = infer_half(df)
    # Pour la tranche de 15 minutes, un tir du temps additionnel de 1re mi-temps reste dans « 31-45 ».
    bucket_minute = np.where(df["half"] == 1, np.minimum(df["minute"], 45), df["minute"])
    df["minute_bucket"] = pd.cut(bucket_minute, bins=MINUTE_BINS, labels=MINUTE_LABELS).astype(str)
    return df
