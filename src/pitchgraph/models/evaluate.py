"""Phase C : graphiques d'évaluation et importance des variables.

Figures écrites dans reports/figures/models (chemin dans config.yaml) :
- comparaison des modèles (MAE, RMSE, R² sur le test, barres d'erreur = écart-type CV) ;
- xG de référence (Understat) vs xG estimé par le meilleur modèle ;
- distribution et structure des erreurs ;
- importance native (coefficients ou importances des arbres) et importance par permutation.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # pas d'écran nécessaire : les figures sont écrites sur disque

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import TransformedTargetRegressor
from sklearn.inspection import permutation_importance

from pitchgraph.config import Config


def inner_regressor(pipe):
    """Retire les enveloppes (bornage, cible logit) pour atteindre le régresseur scikit-learn entraîné."""
    reg = pipe.named_steps["model"].regressor_
    if isinstance(reg, TransformedTargetRegressor):
        reg = reg.regressor_
    return reg


def native_importance(pipe) -> pd.Series:
    """Importance « native » par colonne après one-hot.

    Arbres : feature_importances_ (baisse d'impureté). Linéaire : |coefficient| sur variables normalisées
    (comparable entre variables numériques grâce au StandardScaler ; pour les indicatrices c'est l'écart
    à la catégorie de référence implicite, à lire avec prudence).
    """
    names = pipe.named_steps["prep"].get_feature_names_out()
    reg = inner_regressor(pipe)
    values = reg.feature_importances_ if hasattr(reg, "feature_importances_") else np.abs(reg.coef_)
    return pd.Series(values, index=names).sort_values(ascending=False)


def permutation_table(pipe, X: pd.DataFrame, y: pd.Series, repeats: int, seed: int) -> pd.DataFrame:
    """Importance par permutation sur le TEST, au niveau des variables brutes (avant one-hot).

    On mélange une colonne et on mesure la hausse de RMSE : plus elle monte, plus le modèle dépend
    de cette variable. Calculée sur le test pour mesurer ce qui généralise, pas ce qui a été appris par cœur.
    """
    res = permutation_importance(pipe, X, y, n_repeats=repeats, random_state=seed, scoring="neg_root_mean_squared_error", n_jobs=-1)
    return (
        pd.DataFrame({"feature": X.columns, "rmse_increase_mean": res.importances_mean, "rmse_increase_std": res.importances_std})
        .sort_values("rmse_increase_mean", ascending=False)
        .reset_index(drop=True)
    )


def plot_comparison(metrics: pd.DataFrame, path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    order = metrics["model"]
    for ax, m in zip(axes, ["mae", "rmse", "r2"]):
        colors = ["#1B5E20" if i == 0 else "#90A4AE" for i in range(len(order))]
        ax.barh(order, metrics[f"test_{m}"], xerr=metrics[f"cv_{m}_std"], color=colors, capsize=3)
        ax.invert_yaxis()
        ax.set_title(f"{m.upper()} (test ; barres = écart-type CV)")
    fig.suptitle("Comparaison des modèles (vert = choisi sur la validation croisée)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def plot_pred_vs_ref(y: pd.Series, pred: np.ndarray, label: str, path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for ax, scale in zip(axes, ["linear", "log"]):
        ax.scatter(y, pred, s=12, alpha=0.5, color="#1565C0")
        lo = max(min(y.min(), pred.min()), 1e-3) if scale == "log" else 0
        ax.plot([lo, 1], [lo, 1], color="#C62828", lw=1, label="y = x (estimation parfaite)")
        ax.set_xscale(scale)
        ax.set_yscale(scale)
        ax.set_xlabel("xG Understat (référence)")
        ax.set_ylabel("xG estimé")
        ax.set_title(f"Échelle {'logarithmique' if scale == 'log' else 'linéaire'}")
        ax.legend()
    fig.suptitle(f"xG de référence vs xG estimé — {label} (test)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def plot_errors(y: pd.Series, pred: np.ndarray, label: str, path) -> None:
    err = pred - y.to_numpy()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    axes[0].hist(err, bins=50, color="#1B5E20")
    axes[0].axvline(0, color="#C62828", lw=1)
    axes[0].set_title("Distribution de l'erreur (estimé − référence)")
    axes[0].set_xlabel("erreur")
    axes[1].scatter(y, err, s=12, alpha=0.5, color="#EF6C00")
    axes[1].axhline(0, color="#C62828", lw=1)
    axes[1].set_title("Erreur selon le xG de référence")
    axes[1].set_xlabel("xG Understat")
    axes[1].set_ylabel("erreur")
    fig.suptitle(f"Analyse des erreurs — {label} (test)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def plot_importances(native: pd.Series, perm: pd.DataFrame, label: str, path, top: int = 15) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    n = native.head(top)[::-1]
    axes[0].barh(n.index, n.values, color="#1B5E20")
    axes[0].set_title("Importance native (après one-hot)")
    p = perm.head(top)[::-1]
    axes[1].barh(p["feature"], p["rmse_increase_mean"], xerr=p["rmse_increase_std"], color="#1565C0", capsize=3)
    axes[1].set_title("Importance par permutation (hausse du RMSE, test)")
    fig.suptitle(f"Importance des variables — {label}")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def make_all_figures(cfg: Config, metrics, best_label, best, X_test, y_test, fitted) -> pd.DataFrame:
    out = cfg.path("model_figures")
    pred = best.predict(X_test)
    plot_comparison(metrics, out / "01_model_comparison.png")
    plot_pred_vs_ref(y_test, pred, best_label, out / "02_pred_vs_reference.png")
    plot_errors(y_test, pred, best_label, out / "03_errors.png")
    perm = permutation_table(best, X_test, y_test, cfg["model"]["permutation_repeats"], cfg["seed"])
    plot_importances(native_importance(best), perm, best_label, out / "04_feature_importance.png")
    return perm
