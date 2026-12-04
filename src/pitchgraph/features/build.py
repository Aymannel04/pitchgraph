from __future__ import annotations

import pandas as pd

from pitchgraph.features.context import add_time, game_state
from pitchgraph.features.geometry import add_geometry

COLUMNS = [
    "shot_id", "fixture_id", "understat_id", "date", "match", "side", "is_home", "team", "opponent",
    "minute", "half", "minute_bucket", "player_id", "player", "assisted_by", "assister_id", "has_assist",
    "x", "y", "dist_x", "dist_y", "distance", "angle", "angle_deg", "zone", "zone_3",
    "situation", "shot_type", "last_action",
    "team_goals_before", "opp_goals_before", "score_diff", "game_state",
    "result", "is_goal", "understat_xg",
]


def build_features(shots: pd.DataFrame, own_goals: pd.DataFrame, pitch: dict) -> pd.DataFrame:
    df = game_state(shots, own_goals)
    df = add_time(df)
    df = add_geometry(df, pitch)
    # Tri chronologique : shot_id suit l'ordre réel des événements (voir context.game_state).
    df = df[COLUMNS].sort_values(["date", "fixture_id", "shot_id"], kind="mergesort")
    return df.reset_index(drop=True)
