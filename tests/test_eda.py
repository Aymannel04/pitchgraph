import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from pitchgraph.analysis import eda
from pitchgraph.analysis.pitch import draw_half_pitch, shot_coordinates
from pitchgraph.config import load_config

PITCH = load_config()["pitch"]


def tiny_shots():
    # 2 matchs, équipe A présente dans les deux, équipe B dans un seul, équipe C dans un seul.
    return pd.DataFrame({
        "shot_id": range(6),
        "fixture_id": [1, 1, 1, 2, 2, 2],
        "team": ["A", "A", "B", "A", "C", "C"],
        "player": ["p1", "p1", "p2", "p3", "p4", "p4"],
        "understat_xg": [0.1, 0.5, 0.05, 0.3, 0.02, 0.03],
        "is_goal": [0, 1, 0, 1, 0, 0],
    })


def test_summarize_counts_and_goals_minus_xg():
    out = eda.summarize(tiny_shots(), "team", big_chance=0.3)
    assert out.loc["A", "shots"] == 3
    assert out.loc["A", "xg_total"] == pytest.approx(0.9)
    assert out.loc["A", "big_chances"] == 2  # 0.5 et 0.3 (seuil inclus)
    assert out.loc["A", "goals_minus_xg"] == pytest.approx(2 - 0.9)
    assert out["share_pct"].sum() == pytest.approx(100)


def test_team_table_normalises_by_matches_played():
    teams = eda.team_table(tiny_shots(), big_chance=0.3)
    assert teams.loc["A", "matches"] == 2
    assert teams.loc["A", "shots_per_match"] == pytest.approx(1.5)
    assert teams.loc["C", "xg_per_match"] == pytest.approx(0.05)


def test_angle_examples_two_methods_agree():
    table = eda.angle_examples(PITCH)
    assert np.allclose(table["angle formule (°)"], table["angle deux poteaux (°)"])
    penalty = table.iloc[0]
    assert penalty["angle formule (°)"] == pytest.approx(np.degrees(2 * np.arctan(3.66 / 11)))


def test_shot_coordinates_penalty_spot():
    lateral, depth = shot_coordinates([1 - 11 / PITCH["length_m"]], [0.5], PITCH)
    assert lateral[0] == pytest.approx(0)
    assert depth[0] == pytest.approx(11)


def test_draw_half_pitch_runs_with_goal_at_top():
    fig, ax = plt.subplots()
    draw_half_pitch(ax, PITCH)
    bottom, top = ax.get_ylim()
    assert top < bottom  # axe inversé : profondeur 0 (le but) en haut
    plt.close(fig)
