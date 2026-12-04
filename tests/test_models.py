import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LinearRegression

from pitchgraph.config import load_config
from pitchgraph.models.estimators import MODEL_NAMES, ClippedRegressor, build_pipeline, make_logit_transform
from pitchgraph.models.train import TARGET_TRANSFORMS, feature_columns, regression_metrics, split_by_match


@pytest.fixture(scope="module")
def model_cfg():
    cfg = load_config()["model"]
    # Modèles plus légers pour que les tests restent rapides ; la structure de la pipeline est inchangée.
    cfg = {**cfg, "estimators": {**cfg["estimators"], "random_forest": {"n_estimators": 20}, "gradient_boosting": {"n_estimators": 20}}}
    return cfg


def synthetic_shots(n_matches=30, per_match=20, seed=0):
    # Tirs factices : le xG décroît avec la distance, borné dans ]0, 1[ comme le vrai.
    rng = np.random.default_rng(seed)
    n = n_matches * per_match
    distance = rng.uniform(2, 35, n)
    return pd.DataFrame({
        "fixture_id": np.repeat(np.arange(n_matches), per_match),
        "shot_id": np.arange(n),
        "x": 1 - distance / 105,
        "y": rng.uniform(0.3, 0.7, n),
        "distance": distance,
        "angle": rng.uniform(0.05, 1.5, n),
        "minute": rng.integers(1, 95, n),
        "score_diff": rng.integers(-2, 3, n),
        "situation": rng.choice(["OpenPlay", "FromCorner", "SetPiece"], n),
        "shot_type": rng.choice(["RightFoot", "LeftFoot", "Head"], n),
        "last_action": rng.choice(["Pass", "Cross", "Unknown"], n),
        "zone": rng.choice(["central_box", "edge_of_box"], n),
        "game_state": rng.choice(["drawing", "leading", "trailing"], n),
        "is_home": rng.integers(0, 2, n),
        "half": rng.integers(1, 3, n),
        "understat_xg": 1 / (1 + np.exp(0.2 * distance - 1)),
    })


def test_feature_columns_reject_forbidden(model_cfg):
    assert set(feature_columns(model_cfg)).isdisjoint(model_cfg["forbidden"])
    for bad in ["understat_xg", "result", "player", "fixture_id"]:
        leaky = {**model_cfg, "numeric_features": [*model_cfg["numeric_features"], bad]}
        with pytest.raises(ValueError):
            feature_columns(leaky)


def test_split_by_match_has_no_shared_match_and_is_reproducible():
    df = synthetic_shots()
    train, test = split_by_match(df, "fixture_id", 0.2, 42)
    _, test2 = split_by_match(df, "fixture_id", 0.2, 42)
    assert set(train.fixture_id).isdisjoint(test.fixture_id)
    assert len(train) + len(test) == len(df)
    assert test.fixture_id.nunique() == 6  # 20 % de 30 matchs
    assert test.shot_id.tolist() == test2.shot_id.tolist()


def test_clipped_regressor_bounds_predictions():
    X = np.arange(10, dtype=float).reshape(-1, 1)
    y = X.ravel() / 4 - 0.5  # va de -0.5 à 1.75 : la régression linéaire sort de [0, 1]
    pred = ClippedRegressor(LinearRegression()).fit(X, y).predict(np.array([[-5.0], [4.0], [50.0]]))
    assert pred.min() == 0.0 and pred.max() == 1.0
    assert 0 < pred[1] < 1


def test_logit_transform_round_trip_and_handles_zero_and_one():
    forward, inverse = make_logit_transform(0.001)
    y = np.array([0.0, 0.05, 0.5, 0.9, 1.0])
    z = forward(y)
    assert np.isfinite(z).all()
    back = inverse(z)
    assert np.allclose(back[1:4], y[1:4])
    assert back[0] == pytest.approx(0.001) and back[-1] == pytest.approx(0.999)


def test_regression_metrics_known_values():
    m = regression_metrics([0.0, 1.0], [0.0, 0.5])
    assert m["mae"] == pytest.approx(0.25)
    assert m["rmse"] == pytest.approx(np.sqrt(0.125))


@pytest.mark.parametrize("name", MODEL_NAMES)
@pytest.mark.parametrize("transform", TARGET_TRANSFORMS)
def test_pipelines_predict_probabilities_and_survive_reload(model_cfg, name, transform, tmp_path):
    df = synthetic_shots()
    features = feature_columns(model_cfg)
    pipe = build_pipeline(name, model_cfg, 42, transform).fit(df[features], df["understat_xg"])

    # Une catégorie jamais vue (ex. saisie dans l'app) ne doit pas faire planter la prédiction.
    new = df[features].head(5).copy()
    new["situation"] = "Penalty"
    new["last_action"] = "Rebound"
    pred = pipe.predict(new)
    assert ((pred >= 0) & (pred <= 1)).all()

    path = tmp_path / "model.pkl"
    joblib.dump(pipe, path)
    assert np.allclose(joblib.load(path).predict(df[features]), pipe.predict(df[features]))


def test_pipeline_learns_signal(model_cfg):
    # Sur données synthétiques simples, le meilleur couple doit expliquer l'essentiel de la variance.
    df = synthetic_shots(n_matches=40)
    features = feature_columns(model_cfg)
    train, test = split_by_match(df, "fixture_id", 0.2, 42)
    pipe = build_pipeline("gradient_boosting", model_cfg, 42, "logit").fit(train[features], train["understat_xg"])
    assert regression_metrics(test["understat_xg"], pipe.predict(test[features]))["r2"] > 0.8
