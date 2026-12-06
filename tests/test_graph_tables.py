"""Tests C1 : transferts, passeurs sans tir, absence de passe et intégrité."""

import pandas as pd
import pytest

from pitchgraph.graph.nx_backend import build_nx_graph
from pitchgraph.graph.tables import MATCH_COLUMNS, SHOT_COLUMNS, tables_from_frames


def frames():
    shots = pd.DataFrame([
        {"shot_id": 10, "fixture_id": 100, "player_id": 1, "player": "Alice", "team": "A", "side": "h",
         "assister_id": 2, "assisted_by": "Bob", "understat_xg": .2},
        {"shot_id": 11, "fixture_id": 101, "player_id": 1, "player": "Alice", "team": "B", "side": "h",
         "assister_id": None, "assisted_by": None, "understat_xg": .4},
    ]).assign(minute=20, half=1, x=.9, y=.5, distance=10.5, angle_deg=38., result="MissedShots", is_goal=0,
              shot_type="RightFoot", last_action="Pass", game_state="drawing", zone="central_box", zone_3="close", situation="OpenPlay")
    fixtures = pd.DataFrame([
        {"fixture_id": 100, "home": "A", "away": "B"},
        {"fixture_id": 101, "home": "B", "away": "A"},
        {"fixture_id": 999, "home": "Outside", "away": "A"},
    ]).assign(date=pd.Timestamp("2025-01-01"), home_goals=0, away_goals=0, score="0-0", home_xg=.4, away_xg=.2)
    players = pd.DataFrame({"player_id": [1, 2, 3], "player": ["Alice", "Bob", "Absent"], "position": ["F", None, "M"]})
    return shots, fixtures, players


def test_c1_schema_counts_transfers_and_assister_only():
    tables = tables_from_frames(*frames(), unknown="Unknown")
    expected = {
        "players": ["player_id", "name", "position"], "teams": ["team_id", "name"],
        "matches": MATCH_COLUMNS, "shots": SHOT_COLUMNS, "situations": ["name"], "zones": ["name", "zone_3"],
        "plays_for": ["player_id", "team_id", "n_shots", "n_assists"],
        "participates_in": ["team_id", "fixture_id", "side", "goals"],
        "takes_shot": ["player_id", "shot_id"], "assists": ["player_id", "shot_id"],
        "occurs_in": ["shot_id", "fixture_id"], "has_situation": ["shot_id", "situation"],
        "located_in": ["shot_id", "zone"], "assisted_to": ["assister_id", "shooter_id", "n", "xg"],
    }
    assert set(tables) == set(expected)
    for name, columns in expected.items():
        assert list(tables[name]) == columns
    assert tables["players"].player_id.tolist() == [1, 2]
    assert tables["players"].set_index("player_id").loc[2, "position"] == "Unknown"
    assert len(tables["matches"]) == 2 and len(tables["teams"]) == 2
    assert len(tables["participates_in"]) == 4
    assert tables["assists"].to_dict("records") == [{"player_id": 2, "shot_id": 10}]
    assert tables["assists"].player_id.dtype.kind in "iu"
    contributions = tables["plays_for"].set_index(["player_id", "team_id"])
    assert contributions.loc[(1, "a"), "n_shots"] == 1
    assert contributions.loc[(1, "b"), "n_shots"] == 1
    assert contributions.loc[(2, "a"), "n_assists"] == 1
    assert tables["assisted_to"].iloc[0].xg == pytest.approx(.2)
    graph = build_nx_graph(tables)
    assert graph.number_of_nodes() == 10


def test_input_order_does_not_change_tables():
    data = frames()
    normal = tables_from_frames(*data, unknown="Unknown")
    reversed_tables = tables_from_frames(*(frame.iloc[::-1] for frame in data), unknown="Unknown")
    for key in normal:
        pd.testing.assert_frame_equal(normal[key], reversed_tables[key])


def test_own_goals_are_excluded_and_no_assists_is_valid():
    shots, fixtures, players = frames()
    own_goal = shots.iloc[[0]].assign(shot_id=12, result="OwnGoal", understat_xg=0.)
    shots = pd.concat([shots, own_goal], ignore_index=True).assign(assister_id=float("nan"), assisted_by=None)
    tables = tables_from_frames(shots, fixtures, players, "Unknown")
    assert len(tables["shots"]) == 2
    assert tables["assists"].empty and tables["assisted_to"].empty
    assert tables["players"].player_id.tolist() == [1]
    build_nx_graph(tables)


@pytest.mark.parametrize("case", ["duplicate", "fraction", "missing_match", "wrong_team", "team_collision"])
def test_invalid_inputs_fail_clearly(case):
    shots, fixtures, players = frames()
    if case == "duplicate":
        shots.loc[1, "shot_id"] = 10
    elif case == "fraction":
        shots = shots.astype({"player_id": float})
        shots.loc[0, "player_id"] = 1.5
    elif case == "missing_match":
        fixtures = fixtures[fixtures.fixture_id != 100]
    elif case == "wrong_team":
        shots.loc[0, "team"] = "B"
    else:
        shots["team"] = shots["team"].replace({"A": "Équipe", "B": "Equipe"})
        fixtures[["home", "away"]] = fixtures[["home", "away"]].replace({"A": "Équipe", "B": "Equipe"})
    with pytest.raises(ValueError):
        tables_from_frames(shots, fixtures, players, "Unknown")
