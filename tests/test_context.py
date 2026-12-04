import pandas as pd

from pitchgraph.features.context import add_time, game_state


def make_events():
    shots = pd.DataFrame(
        {
            "fixture_id": [1, 1, 1, 1, 1],
            "shot_id": [10, 11, 12, 13, 14],
            "minute": [5, 20, 30, 60, 80],
            "side": ["h", "a", "h", "a", "h"],
            "result": ["Goal", "SavedShot", "MissedShots", "Goal", "Goal"],
        }
    )
    own_goals = pd.DataFrame(
        {"fixture_id": [1], "shot_id": [99], "minute": [40], "side": ["h"], "result": ["OwnGoal"]}
    )
    return shots, own_goals


def test_score_before_each_shot():
    shots, own_goals = make_events()
    df = game_state(shots, own_goals).set_index("shot_id")
    assert df.loc[10, ["team_goals_before", "opp_goals_before"]].tolist() == [0, 0]
    assert df.loc[11, ["team_goals_before", "opp_goals_before"]].tolist() == [0, 1]
    assert df.loc[12, "game_state"] == "leading"
    assert df.loc[13, ["team_goals_before", "opp_goals_before"]].tolist() == [1, 1]
    assert df.loc[14, ["team_goals_before", "opp_goals_before", "game_state"]].tolist() == [1, 2, "trailing"]


def test_own_goal_counts_for_opponent():
    shots, own_goals = make_events()
    df = game_state(shots, own_goals).set_index("shot_id")
    assert df.loc[13, "team_goals_before"] == 1


def test_half_and_buckets():
    df = add_time(pd.DataFrame({"minute": [3, 45, 46, 93]}))
    assert df["half"].tolist() == [1, 1, 2, 2]
    assert df["minute_bucket"].tolist() == ["0-15", "31-45", "46-60", "90+"]
