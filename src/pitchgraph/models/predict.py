"""Contrat C4 : saisie d'un tir et prédiction avec la pipeline sauvegardée."""

import numpy as np
import pandas as pd

from pitchgraph.features.geometry import add_geometry


def build_shot_row(cfg, x: float, y: float, minute: int, situation: str, shot_type: str,
                   last_action: str = "Unknown", score_diff: int = 0, is_home: int = 1) -> pd.DataFrame:
    if not np.isfinite([x, y, minute, score_diff, is_home]).all():
        raise ValueError("Les valeurs numériques doivent être finies")
    if not 0 <= x <= 1 or not 0 <= y <= 1:
        raise ValueError("x et y doivent appartenir à [0, 1]")
    if int(minute) != minute or not 0 <= minute <= cfg["cleaning"]["max_minute"]:
        raise ValueError("Minute invalide")
    if int(score_diff) != score_diff or is_home not in (0, 1):
        raise ValueError("Écart au score entier et domicile 0/1 attendus")
    if not all(isinstance(s, str) and s.strip() for s in [situation, shot_type, last_action]):
        raise ValueError("Les catégories du tir doivent être renseignées")
    row = pd.DataFrame([{"x": x, "y": y, "minute": int(minute), "situation": situation, "shot_type": shot_type,
                             "last_action": last_action, "score_diff": int(score_diff), "is_home": int(is_home),
                             "half": 1 if minute <= 45 else 2,
                             "game_state": "leading" if score_diff > 0 else "trailing" if score_diff < 0 else "drawing"}])
    row = add_geometry(row, cfg["pitch"])
    columns = cfg["model"]["numeric_features"] + cfg["model"]["categorical_features"]
    return row[columns]


def predict_xg(model, row: pd.DataFrame) -> float:
    if len(row) != 1:
        raise ValueError("Une seule ligne de tir est attendue")
    value = float(model.predict(row)[0])
    if not np.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Le modèle a renvoyé un xG hors de [0, 1]")
    return value


def interpret_xg(value: float, cfg) -> str:
    if not np.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("xG hors de [0, 1]")
    for level in cfg["app"]["xg_levels"]:
        if value <= level["max"]:
            return level["label"]
    raise ValueError("Les niveaux d'interprétation doivent couvrir [0, 1]")


def xg_grid(model, cfg, situation: str, shot_type: str, last_action: str = "Unknown") -> pd.DataFrame:
    """Moitié offensive ; minute/score/domicile fixes, documentés par l'interface."""
    pitch = cfg["pitch"]
    step = cfg["app"]["heatmap_step_m"]
    if not np.isfinite(step) or step <= 0:
        raise ValueError("Le pas de la grille doit être strictement positif")
    lateral = np.linspace(-pitch["width_m"] / 2, pitch["width_m"] / 2, int(np.ceil(pitch["width_m"] / step)) + 1)
    depth = np.linspace(0, pitch["length_m"] / 2, int(np.ceil(pitch["length_m"] / 2 / step)) + 1)
    dy, dx = np.meshgrid(lateral, depth)
    defaults = cfg["app"]["shot_defaults"]
    template = build_shot_row(cfg, **defaults, situation=situation, shot_type=shot_type, last_action=last_action)
    rows = pd.concat([template] * dx.size, ignore_index=True)
    rows["x"] = 1 - dx.ravel() / pitch["length_m"]
    rows["y"] = .5 + dy.ravel() / pitch["width_m"]
    rows = add_geometry(rows, pitch)[template.columns]
    values = np.asarray(model.predict(rows), dtype=float)
    if not np.isfinite(values).all() or not ((values >= 0) & (values <= 1)).all():
        raise ValueError("Grille de prédiction invalide")
    return pd.DataFrame({"lateral_m": dy.ravel(), "depth_m": dx.ravel(), "x": rows.x, "y": rows.y, "xg": values})
