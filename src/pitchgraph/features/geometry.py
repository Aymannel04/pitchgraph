from __future__ import annotations

import numpy as np
import pandas as pd

# Regroupement des 5 zones fines en 3 zones (proche / intermédiaire / éloignée) suggéré par le cahier des charges
ZONES_3 = {
    "six_yard_box": "close",
    "central_box": "close",
    "wide_box": "intermediate",
    "edge_of_box": "intermediate",
    "long_range": "far",
}


def offsets(x, y, pitch: dict) -> tuple[np.ndarray, np.ndarray]:
    # Understat donne x, y normalisés dans [0, 1], but attaqué en x = 1 et centré en y = 0.5.
    # On convertit en mètres sur un terrain 105 x 68 : dx = distance à la ligne de but, dy = écart latéral au centre du but.
    dx = pitch["length_m"] * (1 - np.asarray(x, dtype=float))
    dy = pitch["width_m"] * (np.asarray(y, dtype=float) - 0.5)
    return dx, dy


def distance(x, y, pitch: dict) -> np.ndarray:
    dx, dy = offsets(x, y, pitch)
    return np.hypot(dx, dy)


def angle(x, y, pitch: dict) -> np.ndarray:
    dx, dy = offsets(x, y, pitch)
    # Angle sous lequel le tireur voit les deux poteaux (a = demi-largeur du but, 3.66 m).
    # Formule fermée de l'angle entre les deux directions vers les poteaux : tan(θ) = 2a·dx / (dx² + dy² − a²).
    # atan2 gère le cas où le dénominateur est négatif (tir très proche du but) et garde θ dans [0, π].
    a = pitch["goal_width_m"] / 2
    return np.arctan2(2 * a * dx, dx**2 + dy**2 - a**2)


def zone(x, y, pitch: dict) -> np.ndarray:
    dx, dy = offsets(x, y, pitch)
    ady = np.abs(dy)
    # Zones tirées des vrais marquages : surface de but (5.5 m), surface de réparation (16.5 m), entrée de surface (25 m).
    # L'ordre compte : np.select prend la première condition vraie, donc de la plus proche à la plus éloignée.
    conditions = [
        (dx <= pitch["six_yard_depth_m"]) & (ady <= pitch["six_yard_half_width_m"]),
        (dx <= pitch["box_depth_m"]) & (ady <= pitch["six_yard_half_width_m"]),
        (dx <= pitch["box_depth_m"]) & (ady <= pitch["box_half_width_m"]),
        dx <= pitch["edge_depth_m"],
    ]
    return np.select(conditions, ["six_yard_box", "central_box", "wide_box", "edge_of_box"], default="long_range")


def add_geometry(df: pd.DataFrame, pitch: dict) -> pd.DataFrame:
    df = df.copy()
    dx, dy = offsets(df["x"], df["y"], pitch)
    df["dist_x"] = dx
    df["dist_y"] = dy
    df["distance"] = distance(df["x"], df["y"], pitch)
    df["angle"] = angle(df["x"], df["y"], pitch)
    df["angle_deg"] = np.degrees(df["angle"])
    df["zone"] = zone(df["x"], df["y"], pitch)
    df["zone_3"] = df["zone"].map(ZONES_3)
    return df
