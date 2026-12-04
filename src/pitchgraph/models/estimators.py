"""Briques scikit-learn de la Phase C : prétraitement, bornage [0, 1], cible logit.

Tout est assemblé dans une seule Pipeline pour que l'application Streamlit applique
exactement le même prétraitement que l'entraînement (on sauvegarde la pipeline entière).
"""

from __future__ import annotations

from functools import partial
from typing import Any

import numpy as np
from scipy.special import expit, logit
from sklearn.base import BaseEstimator, RegressorMixin, clone
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

MODEL_NAMES = ("linear", "random_forest", "gradient_boosting")


def _as_str(values):
    # is_home et half sont des entiers : on les traite comme des catégories (texte) pour le OneHotEncoder.
    return values.astype(str)


def build_preprocessor(numeric: list[str], categorical: list[str], scale: bool, min_frequency: int) -> ColumnTransformer:
    """ColumnTransformer : imputation + (normalisation) pour le numérique, imputation + one-hot pour le catégoriel.

    La normalisation n'est utile que pour la régression linéaire ; les arbres y sont insensibles.
    handle_unknown="infrequent_if_exist" : une catégorie jamais vue (ex. saisie dans l'app) tombe
    dans la colonne "infrequent" au lieu de faire planter la prédiction.
    """
    num_steps: list[tuple[str, Any]] = [("impute", SimpleImputer(strategy="median"))]
    if scale:
        num_steps.append(("scale", StandardScaler()))
    cat_steps = [
        ("to_str", FunctionTransformer(_as_str, feature_names_out="one-to-one")),
        ("impute", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=min_frequency, sparse_output=False)),
    ]
    return ColumnTransformer(
        [("num", Pipeline(num_steps), numeric), ("cat", Pipeline(cat_steps), categorical)],
        verbose_feature_names_out=True,
    )


class ClippedRegressor(RegressorMixin, BaseEstimator):
    """Enveloppe qui borne les prédictions dans [low, high].

    Un xG est une probabilité : une régression linéaire peut sortir -0,05 ou 1,1, ce qui n'a pas de sens.
    Le bornage est fait dans le modèle sauvegardé lui-même, pas après coup, pour que l'app en profite.
    """

    def __init__(self, regressor=None, low: float = 0.0, high: float = 1.0):
        self.regressor = regressor
        self.low = low
        self.high = high

    def fit(self, X, y):
        self.regressor_ = clone(self.regressor).fit(X, y)
        return self

    def predict(self, X):
        return np.clip(self.regressor_.predict(X), self.low, self.high)


def clipped_logit(y, eps: float):
    """logit(y) après bornage à [eps, 1 - eps], car logit(0) = -inf."""
    return logit(np.clip(y, eps, 1 - eps))


def make_logit_transform(eps: float):
    """Fonctions directe/inverse pour entraîner sur logit(xG) puis revenir en probabilité.

    Pourquoi : xG est très concentré près de 0 (médiane ≈ 0,06) avec une longue traîne vers 1.
    Sur l'échelle logit la cible est plus symétrique ; expit garantit une sortie dans ]0, 1[.
    partial (et non une fonction locale) pour que la pipeline reste sérialisable avec joblib.
    """
    return partial(clipped_logit, eps=eps), expit


def base_regressor(name: str, params: dict[str, Any], seed: int):
    if name == "linear":
        return LinearRegression(**params)
    if name == "random_forest":
        return RandomForestRegressor(random_state=seed, n_jobs=-1, **params)
    if name == "gradient_boosting":
        return GradientBoostingRegressor(random_state=seed, **params)
    raise ValueError(f"modèle inconnu : {name}")


def build_pipeline(name: str, model_cfg: dict[str, Any], seed: int, target_transform: str = "identity") -> Pipeline:
    """Pipeline complète : prétraitement -> régresseur (cible brute bornée, ou cible logit)."""
    pre = build_preprocessor(
        model_cfg["numeric_features"],
        model_cfg["categorical_features"],
        scale=(name == "linear"),
        min_frequency=model_cfg["min_category_frequency"],
    )
    reg = base_regressor(name, model_cfg["estimators"].get(name) or {}, seed)
    if target_transform == "logit":
        forward, inverse = make_logit_transform(model_cfg["logit_eps"])
        # check_inverse=False : le bornage eps rend l'aller-retour volontairement inexact aux extrêmes.
        reg = TransformedTargetRegressor(regressor=reg, func=forward, inverse_func=inverse, check_inverse=False)
    elif target_transform != "identity":
        raise ValueError(f"transformation inconnue : {target_transform}")
    return Pipeline([("prep", pre), ("model", ClippedRegressor(reg))])
