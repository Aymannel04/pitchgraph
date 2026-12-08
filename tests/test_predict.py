"""Contrat C4 : géométrie partagée, colonnes, validation et pipeline entière."""

import numpy as np
import pandas as pd
import pytest

from pitchgraph.config import load_config
from pitchgraph.features.geometry import add_geometry
from pitchgraph.models.estimators import build_pipeline
from pitchgraph.models.predict import build_shot_row, interpret_xg, predict_xg, xg_grid


@pytest.fixture
def cfg():
    return load_config()


@pytest.fixture
def model(cfg):
    # Six occasions contrôlées : le penalty est plus dangereux que le tir de loin.
    rows, targets = [], []
    for situation in ("OpenPlay", "Penalty"):
        for x, target in ((.70, .03), (.90, .15), (.95, .4)):
            rows.append(build_shot_row(cfg, x, .5, 60, situation, "RightFoot", "Pass"))
            targets.append(.76 if situation == "Penalty" else target)
    model_cfg = {**cfg["model"], "min_category_frequency": 1}
    return build_pipeline("linear", model_cfg, cfg["seed"], "logit").fit(pd.concat(rows), targets)


def test_row_matches_shared_geometry_and_training_columns(cfg):
    row = build_shot_row(cfg, .9, .4, 30, "OpenPlay", "Head", "Cross", -1, 0)
    assert list(row) == cfg["model"]["numeric_features"] + cfg["model"]["categorical_features"]
    expected = add_geometry(pd.DataFrame({"x": [.9], "y": [.4]}), cfg["pitch"])
    for col in ("distance", "angle", "zone"):
        assert row[col].iloc[0] == expected[col].iloc[0]
    assert row.half.iloc[0] == 1 and row.game_state.iloc[0] == "trailing"
    assert build_shot_row(cfg, .9, .5, 46, "OpenPlay", "Head").half.iloc[0] == 2


@pytest.mark.parametrize("changes", [{"x": -1}, {"y": 1.1}, {"minute": -1}, {"minute": 1.5},
                                    {"score_diff": .5}, {"is_home": 2}, {"x": np.nan}, {"situation": ""}])
def test_invalid_shots_rejected(cfg, changes):
    values = {"x": .9, "y": .5, "minute": 60, "situation": "OpenPlay", "shot_type": "RightFoot"}
    with pytest.raises(ValueError):
        build_shot_row(cfg, **(values | changes))


def test_prediction_uses_pipeline_and_penalty_exceeds_long_shot(cfg, model):
    penalty = build_shot_row(cfg, 1 - 11 / cfg["pitch"]["length_m"], .5, 60, "Penalty", "RightFoot", "Pass")
    distant = build_shot_row(cfg, .7, .5, 60, "OpenPlay", "RightFoot", "Pass")
    assert predict_xg(model, penalty) == pytest.approx(model.predict(penalty)[0])
    assert predict_xg(model, penalty) > predict_xg(model, distant)
    with pytest.raises(ValueError):
        predict_xg(model, pd.concat([penalty, distant]))


def test_grid_matches_individual_prediction(cfg, model):
    cfg.data["app"]["heatmap_step_m"] = 10.
    grid = xg_grid(model, cfg, "OpenPlay", "RightFoot", "Pass")
    assert grid.x.between(.5, 1).all() and grid.y.between(0, 1).all()
    assert grid.xg.between(0, 1).all()
    point = grid.iloc[len(grid) // 2]
    defaults = {**cfg["app"]["shot_defaults"], "x": point.x, "y": point.y}
    row = build_shot_row(cfg, **defaults, situation="OpenPlay", shot_type="RightFoot", last_action="Pass")
    assert point.xg == pytest.approx(predict_xg(model, row))


def test_interpretation_thresholds(cfg):
    assert interpret_xg(.05, cfg) == cfg["app"]["xg_levels"][0]["label"]
    assert interpret_xg(1, cfg) == cfg["app"]["xg_levels"][-1]["label"]
    with pytest.raises(ValueError):
        interpret_xg(1.1, cfg)
