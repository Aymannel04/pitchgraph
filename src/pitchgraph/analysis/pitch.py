"""Dessin d'une moitié de terrain (Matplotlib) et conversion des coordonnées Understat.

Repère choisi pour toutes les cartes de tirs :
- axe horizontal = écart latéral au centre du but en mètres (dY, de -34 à +34) ;
- axe vertical   = distance à la ligne de but en mètres (dX, 0 = ligne de but, 52,5 = ligne médiane).
On affiche le but en haut, comme le voit un spectateur placé derrière le tireur.
C'est exactement le repère des features (dist_x, dist_y) : une carte et un calcul de distance parlent la même langue.
"""

from __future__ import annotations

import numpy as np
from matplotlib.patches import Arc, Rectangle

from pitchgraph.features.geometry import offsets

PENALTY_SPOT_M = 11.0  # distance réglementaire du point de penalty à la ligne de but
ARC_RADIUS_M = 9.15  # rayon de l'arc de surface et du rond central


def shot_coordinates(x, y, pitch: dict) -> tuple[np.ndarray, np.ndarray]:
    """Coordonnées de tracé (latéral, profondeur) en mètres à partir de x, y Understat normalisés."""
    dx, dy = offsets(x, y, pitch)
    return dy, dx


def draw_half_pitch(ax, pitch: dict, color: str = "#4A5560", lw: float = 1.2, background: str = "#F4F8F4"):
    """Trace la moitié offensive du terrain (105 x 68 m) avec les vrais marquages."""
    half_w, half_l = pitch["width_m"] / 2, pitch["length_m"] / 2
    goal_half = pitch["goal_width_m"] / 2
    ax.set_facecolor(background)
    line = {"color": color, "lw": lw, "fill": False}

    ax.add_patch(Rectangle((-half_w, 0), 2 * half_w, half_l, **line))  # lignes de touche, de but, médiane
    ax.add_patch(Rectangle((-pitch["box_half_width_m"], 0), 2 * pitch["box_half_width_m"], pitch["box_depth_m"], **line))
    ax.add_patch(Rectangle((-pitch["six_yard_half_width_m"], 0), 2 * pitch["six_yard_half_width_m"], pitch["six_yard_depth_m"], **line))
    ax.add_patch(Rectangle((-goal_half, -2), 2 * goal_half, 2, **line))  # cage (2 m de profondeur, purement visuel)
    ax.plot(0, PENALTY_SPOT_M, "o", color=color, ms=2.5)

    # Arc de surface : partie du cercle de 9,15 m autour du point de penalty qui sort de la surface.
    # Il commence là où le cercle croise la ligne des 16,5 m : cos(t) = (16,5 - 11) / 9,15.
    t = np.degrees(np.arccos((pitch["box_depth_m"] - PENALTY_SPOT_M) / ARC_RADIUS_M))
    ax.add_patch(Arc((0, PENALTY_SPOT_M), 2 * ARC_RADIUS_M, 2 * ARC_RADIUS_M, theta1=90 - t, theta2=90 + t, color=color, lw=lw))
    ax.add_patch(Arc((0, half_l), 2 * ARC_RADIUS_M, 2 * ARC_RADIUS_M, theta1=180, theta2=360, color=color, lw=lw))

    ax.set_xlim(-half_w - 1, half_w + 1)
    ax.set_ylim(half_l + 1, -3)  # axe inversé : le but (profondeur 0) en haut
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    return ax
