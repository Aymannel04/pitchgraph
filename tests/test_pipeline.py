import pandas as pd
import pytest

from pitchgraph.config import load_config
from pitchgraph.data.sample import sample_matches


def synthetic_shots(n_matches=40, shots_per_match=30, n_teams=10):
    rows = []
    for m in range(n_matches):
        home, away = f"T{m % n_teams}", f"T{(m + 1) % n_teams}"
        for s in range(shots_per_match):
            rows.append({"fixture_id": m, "team": home if s % 2 else away, "player_id": s, "shot_id": m * 100 + s})
    return pd.DataFrame(rows)


def test_sample_is_reproducible_and_covers_teams():
    shots = synthetic_shots()
    a, info = sample_matches(shots, target=300, seed=42, min_shots=200, max_shots=600)
    b, _ = sample_matches(shots, target=300, seed=42, min_shots=200, max_shots=600)
    assert a["shot_id"].tolist() == b["shot_id"].tolist()
    assert info["teams"] == info["teams_total"]
    assert a.groupby("fixture_id").size().eq(30).all()


def test_sample_respects_bounds():
    with pytest.raises(ValueError):
        sample_matches(synthetic_shots(), target=300, seed=42, min_shots=10, max_shots=100)


def test_model_features_exclude_forbidden_columns():
    cfg = load_config()
    model = cfg["model"]
    features = set(model["numeric_features"]) | set(model["categorical_features"])
    assert not features & set(model["forbidden"])
    assert model["target"] in model["forbidden"]


def test_processed_file_has_no_leakage_columns_in_features():
    cfg = load_config()
    path = cfg.file("processed", "course_file")
    if not path.exists():
        pytest.skip("lancer d'abord le pipeline")
    df = pd.read_csv(path)
    model = cfg["model"]
    for col in model["numeric_features"] + model["categorical_features"] + [model["target"], model["group"]]:
        assert col in df.columns
    assert df["understat_xg"].between(0, 1).all()
    assert cfg["sample"]["min_shots"] <= len(df) <= cfg["sample"]["max_shots"]
    assert df["team"].nunique() == 20
    assert (df["result"] != "OwnGoal").all()
