import pandas as pd

from pitchgraph.features.context import add_time, game_state


def make_events():
    shots = pd.DataFrame(
        {
            "fixture_id": [1, 1, 1, 1, 1],
            "shot_id": [10, 11, 12, 14, 15],
            "minute": [5, 20, 30, 60, 80],
            "side": ["h", "a", "h", "a", "h"],
            "result": ["Goal", "SavedShot", "MissedShots", "Goal", "Goal"],
        }
    )
    own_goals = pd.DataFrame(
        {"fixture_id": [1], "shot_id": [13], "minute": [40], "side": ["h"], "result": ["OwnGoal"]}
    )
    return shots, own_goals


def test_score_before_each_shot():
    shots, own_goals = make_events()
    df = game_state(shots, own_goals).set_index("shot_id")
    assert df.loc[10, ["team_goals_before", "opp_goals_before"]].tolist() == [0, 0]
    assert df.loc[11, ["team_goals_before", "opp_goals_before"]].tolist() == [0, 1]
    assert df.loc[12, "game_state"] == "leading"
    assert df.loc[14, ["team_goals_before", "opp_goals_before"]].tolist() == [1, 1]
    assert df.loc[15, ["team_goals_before", "opp_goals_before", "game_state"]].tolist() == [1, 2, "trailing"]


def test_own_goal_counts_for_opponent():
    shots, own_goals = make_events()
    df = game_state(shots, own_goals).set_index("shot_id")
    assert df.loc[14, "team_goals_before"] == 1


def test_half_and_buckets():
    df = add_time(pd.DataFrame({"fixture_id": 1, "shot_id": [1, 2, 3, 4], "minute": [3, 45, 46, 93]}))
    assert df["half"].tolist() == [1, 1, 2, 2]
    assert df["minute_bucket"].tolist() == ["0-15", "31-45", "46-60", "90+"]


def stoppage_match():
    # Cas réel observé : but à 45+5 (noté 50) PUIS but de la 2e mi-temps à la 48e. shot_id = ordre chronologique.
    shots = pd.DataFrame({
        "fixture_id": 1,
        "shot_id": [1, 2, 3, 4, 5],
        "minute": [44, 47, 50, 48, 70],
        "side": ["h", "h", "h", "a", "h"],
        "result": ["MissedShots", "SavedShot", "Goal", "Goal", "MissedShots"],
    })
    return shots, shots.iloc[0:0]


def test_first_half_stoppage_time_detected():
    df = add_time(stoppage_match()[0]).set_index("shot_id")
    assert df["half"].tolist() == [1, 1, 1, 2, 2]
    assert df.loc[3, "minute_bucket"] == "31-45"
    assert df.loc[4, "minute_bucket"] == "46-60"


def test_score_follows_shot_order_not_minute():
    shots, own_goals = stoppage_match()
    df = game_state(shots, own_goals).set_index("shot_id")
    # Au tir de la 48e (2e mi-temps), le but de 45+5 (noté 50) est DÉJÀ marqué.
    assert df.loc[4, ["team_goals_before", "opp_goals_before"]].tolist() == [0, 1]


def test_half_without_visible_drop_uses_minute_rule():
    df = add_time(pd.DataFrame({"fixture_id": 1, "shot_id": [1, 2, 3], "minute": [40, 47, 60]}))
    assert df["half"].tolist() == [1, 2, 2]
