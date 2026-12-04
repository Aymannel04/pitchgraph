"""Phase C : régression supervisée de understat_xg.

Lancement : python -m pitchgraph.models.train  (lit config/config.yaml)

Étapes :
1. chargement de l'échantillon et contrôle anti-fuite des variables d'entrée ;
2. séparation 80/20 PAR MATCH (GroupShuffleSplit sur fixture_id) ;
3. validation croisée GroupKFold sur l'entraînement pour 3 modèles x 2 cibles (brute, logit) ;
4. choix du meilleur sur la moyenne de validation croisée (le test n'intervient jamais dans le choix) ;
5. évaluation sur le test, figures, sauvegarde de la pipeline complète et contrôle après rechargement.

Rappel : le modèle apprend à REPRODUIRE le xG d'Understat, il ne prédit pas si le tir finit en but.
"""

from __future__ import annotations

import argparse
import json
import platform
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit

from pitchgraph.config import Config, load_config
from pitchgraph.models.estimators import MODEL_NAMES, build_pipeline

TARGET_TRANSFORMS = ("identity", "logit")
# 6 décimales : assez pour comparer, et évite que le bruit de calcul parallèle (dernier chiffre) change les fichiers versionnés.
CSV_FLOAT = "%.6f"


def feature_columns(model_cfg: dict[str, Any]) -> list[str]:
    """Liste des entrées du modèle, après contrôle qu'aucune n'est interdite (cible, résultat, IDs, noms)."""
    features = list(model_cfg["numeric_features"]) + list(model_cfg["categorical_features"])
    leaked = sorted(set(features) & set(model_cfg["forbidden"]))
    if leaked:
        raise ValueError(f"variables interdites dans les entrées du modèle : {leaked}")
    if len(set(features)) != len(features):
        raise ValueError("variable présente deux fois dans les entrées du modèle")
    return features


def load_shots(cfg: Config) -> pd.DataFrame:
    key = "course_file" if cfg["mode"] == "course" else "full_file"
    path = cfg.file("processed", key)
    if not path.is_file():
        raise FileNotFoundError(f"{path} introuvable : lancer d'abord python -m pitchgraph.pipeline")
    return pd.read_csv(path)


def split_by_match(df: pd.DataFrame, group: str, test_size: float, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Séparation entraînement/test par match.

    Anti-fuite : deux tirs d'un même match partagent le contexte (équipes, score, rythme).
    Les couper entre train et test gonflerait artificiellement les scores. On sépare donc
    des matchs entiers ; test_size porte sur la proportion de matchs, pas de tirs.
    """
    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    train_idx, test_idx = next(splitter.split(df, groups=df[group]))
    return df.iloc[train_idx].reset_index(drop=True), df.iloc[test_idx].reset_index(drop=True)


def regression_metrics(y_true, y_pred) -> dict[str, float]:
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "r2": float(r2_score(y_true, y_pred)),
    }


def candidate_label(name: str, transform: str) -> str:
    return name if transform == "identity" else f"{name}+logit"


def cross_validate_candidate(pipe, X: pd.DataFrame, y: pd.Series, groups: pd.Series, n_folds: int) -> list[dict[str, float]]:
    """GroupKFold : chaque pli de validation contient des matchs jamais vus à l'entraînement du pli.

    Boucle écrite à la main (plutôt que cross_validate) pour calculer MAE/RMSE/R² avec la même
    fonction que sur le test : les chiffres sont directement comparables.
    """
    rows = []
    for fold, (tr, va) in enumerate(GroupKFold(n_splits=n_folds).split(X, y, groups)):
        fitted = sklearn.clone(pipe).fit(X.iloc[tr], y.iloc[tr])
        rows.append({"fold": fold, **regression_metrics(y.iloc[va], fitted.predict(X.iloc[va]))})
    return rows


def run(cfg: Config, make_figures: bool = True) -> dict[str, Any]:
    model_cfg = cfg["model"]
    seed = cfg["seed"]
    features = feature_columns(model_cfg)
    target, group = model_cfg["target"], model_cfg["group"]

    df = load_shots(cfg)
    train, test = split_by_match(df, group, model_cfg["test_size"], seed)
    # Garde-fou : aucun match ne doit apparaître des deux côtés.
    assert not set(train[group]) & set(test[group]), "fuite : un match est à la fois en train et en test"
    X_train, y_train = train[features], train[target]
    X_test, y_test = test[features], test[target]
    print(f"[1/4] split par match : train {len(train)} tirs / {train[group].nunique()} matchs, "
          f"test {len(test)} tirs / {test[group].nunique()} matchs")

    cv_rows, test_rows, fitted = [], [], {}
    for name in MODEL_NAMES:
        for transform in TARGET_TRANSFORMS:
            label = candidate_label(name, transform)
            pipe = build_pipeline(name, model_cfg, seed, transform)
            folds = cross_validate_candidate(pipe, X_train, y_train, train[group], model_cfg["cv_folds"])
            cv_rows += [{"model": label, **f} for f in folds]
            fitted[label] = pipe.fit(X_train, y_train)
            test_rows.append({"model": label, "base_model": name, "target_transform": transform,
                              **regression_metrics(y_test, fitted[label].predict(X_test))})
            print(f"      {label:<26} CV RMSE {np.mean([f['rmse'] for f in folds]):.4f}")

    cv = pd.DataFrame(cv_rows)
    cv_summary = cv.groupby("model")[["mae", "rmse", "r2"]].agg(["mean", "std"])
    cv_summary.columns = [f"cv_{m}_{s}" for m, s in cv_summary.columns]
    metrics = pd.DataFrame(test_rows).rename(columns={"mae": "test_mae", "rmse": "test_rmse", "r2": "test_r2"})
    metrics = metrics.merge(cv_summary, left_on="model", right_index=True)

    # Sélection sur la validation croisée uniquement ; RMSE et MAE : plus petit = meilleur, R² : plus grand = meilleur.
    sel = model_cfg["selection_metric"]
    metrics = metrics.sort_values(f"cv_{sel}_mean", ascending=(sel != "r2")).reset_index(drop=True)
    best_label = metrics.loc[0, "model"]
    best = fitted[best_label]
    print(f"[2/4] meilleur modèle (CV {sel}) : {best_label}")

    models_dir = cfg.path("models")
    best_path = cfg.file("models", "best_model")
    joblib.dump(best, best_path)
    metrics.to_csv(cfg.file("models", "metrics"), index=False, float_format=CSV_FLOAT)
    cv.to_csv(cfg.file("models", "cv_metrics"), index=False, float_format=CSV_FLOAT)

    # Contrôle après rechargement : la pipeline sauvegardée doit redonner exactement les mêmes prédictions.
    reloaded = joblib.load(best_path)
    pred_best = best.predict(X_test)
    reload_ok = bool(np.allclose(reloaded.predict(X_test), pred_best))
    if not reload_ok:
        raise RuntimeError("le modèle rechargé ne redonne pas les mêmes prédictions")
    print(f"[3/4] sauvegarde : {best_path.relative_to(cfg.root)} (rechargement vérifié)")

    predictions = test[[cfg["model"]["group"], "shot_id", "player", "team", "situation", "shot_type", "zone", target]].copy()
    for label, pipe in fitted.items():
        predictions[f"pred_{label}"] = pipe.predict(X_test)
    predictions.to_csv(cfg.file("models", "predictions"), index=False, float_format=CSV_FLOAT)

    permutation = None
    if make_figures:
        from pitchgraph.models.evaluate import make_all_figures

        permutation = make_all_figures(cfg, metrics, best_label, best, X_test, y_test, fitted)
        permutation.to_csv(cfg.file("models", "permutation"), index=False, float_format=CSV_FLOAT)
        print(f"[4/4] figures : {cfg.path('model_figures').relative_to(cfg.root)}")

    summary = {
        "mode": cfg["mode"],
        "seed": seed,
        "target": target,
        "features": features,
        "n_train": len(train),
        "n_test": len(test),
        "n_train_matches": int(train[group].nunique()),
        "n_test_matches": int(test[group].nunique()),
        "selection_metric": f"cv_{sel}_mean",
        "best_model": best_label,
        "best_test_metrics": {k: float(metrics.loc[0, f"test_{k}"]) for k in ("mae", "rmse", "r2")},
        "best_cv_metrics": {k: float(metrics.loc[0, f"cv_{k}_mean"]) for k in ("mae", "rmse", "r2")},
        "reload_check": reload_ok,
        "prediction_range": [float(pred_best.min()), float(pred_best.max())],
        "versions": {"python": platform.python_version(), "sklearn": sklearn.__version__, "pandas": pd.__version__},
    }
    with open(models_dir / cfg["outputs"]["model_card"], "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)
    return {"summary": summary, "metrics": metrics, "cv": cv, "permutation": permutation, "model": best}


def main() -> None:
    parser = argparse.ArgumentParser(description="PitchGraph Phase C : entraînement des modèles xG")
    parser.add_argument("--mode", choices=["course", "full"], default=None)
    parser.add_argument("--config", default=None)
    parser.add_argument("--no-figures", action="store_true")
    args = parser.parse_args()
    cfg = load_config(args.config, mode=args.mode)
    result = run(cfg, make_figures=not args.no_figures)
    cols = ["model", "cv_rmse_mean", "cv_r2_mean", "test_mae", "test_rmse", "test_r2"]
    print(result["metrics"][cols].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
