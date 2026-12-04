"""Phase B : analyse exploratoire des tirs (tableaux + figures).

Lancement : python -m pitchgraph.analysis.eda  (écrit les figures dans reports/figures/eda)

Organisation : chaque analyse du cahier des charges (B.1) a une fonction « tableau » qui renvoie
un DataFrame, et une fonction « figure » qui renvoie une figure Matplotlib. Le notebook 02 les
appelle et commente ; le module garantit que les chiffres du notebook et des figures sont identiques.

Remarque : l'EDA peut utiliser `result` / `is_goal` (on décrit les données). Ces colonnes restent
interdites comme ENTRÉES du modèle (Phase C).
"""

from __future__ import annotations

import argparse

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from pitchgraph.analysis.pitch import draw_half_pitch, shot_coordinates
from pitchgraph.config import Config, load_config

GREEN, BLUE, RED, AMBER, GREY = "#1B5E20", "#1565C0", "#C62828", "#EF6C00", "#90A4AE"
ZONE3_ORDER = ["close", "intermediate", "far"]
ZONE_ORDER = ["six_yard_box", "central_box", "wide_box", "edge_of_box", "long_range"]
CORR_COLUMNS = ["x", "y", "distance", "angle", "minute", "score_diff", "understat_xg", "is_goal"]


# ---------------------------------------------------------------- tableaux génériques
def summarize(df: pd.DataFrame, by: str | list[str], big_chance: float) -> pd.DataFrame:
    """Résumé standard d'un groupe de tirs : volume, xG total et moyen, buts, grosses occasions."""
    g = df.groupby(by, observed=True)
    out = pd.DataFrame({
        "shots": g.size(),
        "xg_total": g["understat_xg"].sum(),
        "xg_mean": g["understat_xg"].mean(),
        "xg_median": g["understat_xg"].median(),
        "goals": g["is_goal"].sum(),
        "big_chances": g["understat_xg"].apply(lambda s: int((s >= big_chance).sum())),
    })
    out["share_pct"] = 100 * out["shots"] / len(df)
    # Conversion réelle vs xG : buts − xG > 0 signifie « plus de buts que la qualité des occasions ne le laissait attendre ».
    out["goals_minus_xg"] = out["goals"] - out["xg_total"]
    return out


# ---------------------------------------------------------------- B.1 analyse temporelle
def temporal_tables(df: pd.DataFrame, big_chance: float, bin_width: int) -> dict[str, pd.DataFrame]:
    bins = np.arange(0, df["minute"].max() + bin_width, bin_width)
    binned = df.assign(minute_bin=pd.cut(df["minute"], bins=bins, right=True, include_lowest=True))
    by_bin = summarize(binned, "minute_bin", big_chance)
    return {
        "by_half": summarize(df, "half", big_chance),
        "by_bucket": summarize(df, "minute_bucket", big_chance).reindex(sorted(df["minute_bucket"].unique(), key=_bucket_key)),
        "by_bin": by_bin,
        "peak_bins": by_bin.sort_values("shots", ascending=False).head(3),
    }


def _bucket_key(label: str) -> int:
    # "0-15", "16-30", …, "90+" : tri sur le premier nombre.
    return int(label.split("-")[0].rstrip("+"))


def temporal_figure(df: pd.DataFrame, bin_width: int):
    fig, axes = plt.subplots(1, 2, figsize=(14, 4.5), gridspec_kw={"width_ratios": [2.2, 1]})
    bins = np.arange(0, df["minute"].max() + bin_width, bin_width)
    # Histogramme empilé par mi-temps : la tranche 46-50 mélange le temps additionnel de 1re mi-temps
    # (noté 46, 47… par Understat) et le début de la 2e mi-temps.
    axes[0].hist([df.loc[df["half"] == 1, "minute"], df.loc[df["half"] == 2, "minute"]], bins=bins, stacked=True,
                 color=[GREEN, BLUE], edgecolor="white", label=["1re mi-temps", "2e mi-temps"])
    for m in (45, 90):
        axes[0].axvline(m, color=RED, ls="--", lw=1)
    axes[0].legend()
    axes[0].set_title(f"Tirs par tranche de {bin_width} minutes (pointillés : 45e et 90e)")
    axes[0].set_xlabel("minute")
    axes[0].set_ylabel("nombre de tirs")
    halves = df.groupby("half").agg(shots=("shot_id", "size"), xg=("understat_xg", "sum"))
    x = np.arange(len(halves))
    axes[1].bar(x - 0.2, halves["shots"], 0.4, color=GREEN, label="tirs")
    axes[1].bar(x + 0.2, halves["xg"] * 10, 0.4, color=BLUE, label="xG cumulé × 10")
    axes[1].set_xticks(x, [f"{h}re mi-temps" if h == 1 else f"{h}e mi-temps" for h in halves.index])
    axes[1].set_title("1re vs 2e mi-temps")
    axes[1].legend()
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- B.1 analyse individuelle
def individual_tables(df: pd.DataFrame, big_chance: float, top_n: int, min_shots: int) -> dict[str, pd.DataFrame]:
    players = summarize(df, ["player", "team"], big_chance).reset_index()
    regular = players[players["shots"] >= min_shots]
    return {
        "players": players,
        "top_shots": players.sort_values(["shots", "xg_total"], ascending=False).head(top_n),
        "top_xg": players.sort_values("xg_total", ascending=False).head(top_n),
        "top_xg_mean": regular.sort_values("xg_mean", ascending=False).head(top_n),
    }


def individual_figure(players: pd.DataFrame, top_n: int, min_shots: int):
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    top = players.sort_values("xg_total", ascending=False).head(top_n)[::-1]
    axes[0].barh(top["player"], top["xg_total"], color=GREEN, label="xG cumulé")
    axes[0].scatter(top["goals"], top["player"], color=RED, zorder=3, label="buts réels")
    axes[0].set_title(f"Top {top_n} joueurs par xG cumulé")
    axes[0].legend()

    reg = players[players["shots"] >= min_shots]
    axes[1].scatter(players["shots"], players["xg_mean"], s=12, color=GREY, alpha=0.5, label=f"< {min_shots} tirs")
    axes[1].scatter(reg["shots"], reg["xg_mean"], s=25, color=BLUE, label=f"≥ {min_shots} tirs")
    # Noms affichés pour les profils extrêmes : gros volume ou occasions de très bonne qualité.
    labelled = pd.concat([reg.nlargest(5, "shots"), reg.nlargest(4, "xg_mean")]).drop_duplicates("player")
    for i, (_, r) in enumerate(labelled.sort_values("shots").iterrows()):
        # Décalage vertical alterné pour que deux joueurs voisins ne se chevauchent pas.
        axes[1].annotate(r["player"], (r["shots"], r["xg_mean"]), fontsize=8, xytext=(4, 8 if i % 2 else -11), textcoords="offset points")
    axes[1].axhline(players["xg_total"].sum() / players["shots"].sum(), color=RED, ls="--", lw=1, label="xG moyen global")
    axes[1].set_xlabel("nombre de tirs")
    axes[1].set_ylabel("xG moyen par tir")
    axes[1].set_title("Volume vs qualité des tirs par joueur")
    axes[1].legend()
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- B.1 analyse collective
def team_table(df: pd.DataFrame, big_chance: float) -> pd.DataFrame:
    """Résumé par équipe, ramené au nombre de matchs.

    Indispensable ici : l'échantillon contient des matchs entiers tirés au hasard, donc toutes les
    équipes n'ont pas joué le même nombre de matchs. Comparer des totaux bruts favoriserait celles
    qui ont plus de matchs ; on compare donc aussi par match.
    """
    teams = summarize(df, "team", big_chance)
    teams["matches"] = df.groupby("team")["fixture_id"].nunique()
    teams["shots_per_match"] = teams["shots"] / teams["matches"]
    teams["xg_per_match"] = teams["xg_total"] / teams["matches"]
    teams["big_chance_pct"] = 100 * teams["big_chances"] / teams["shots"]
    return teams.sort_values("xg_per_match", ascending=False)


def team_figure(teams: pd.DataFrame):
    fig, axes = plt.subplots(1, 3, figsize=(18, 6.5), sharey=True)
    t = teams.sort_values("xg_per_match")
    axes[0].barh(t.index, t["shots_per_match"], color=GREEN)
    axes[0].set_title("Tirs par match")
    axes[1].barh(t.index, t["xg_per_match"], color=BLUE)
    axes[1].set_title("xG cumulé par match")
    axes[2].barh(t.index, t["xg_mean"], color=AMBER)
    axes[2].set_title("xG moyen par tir (dangerosité)")
    for ax, col in zip(axes, ["shots_per_match", "xg_per_match", "xg_mean"]):
        for i, (v, n) in enumerate(zip(t[col], t["matches"])):
            if col == "shots_per_match":
                ax.text(v, i, f" {n} m.", va="center", fontsize=7, color="#555")
    fig.suptitle("Comparaison des équipes (« m. » = matchs présents dans l'échantillon)")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- B.1 analyse spatiale
def spatial_tables(df: pd.DataFrame, big_chance: float) -> dict[str, pd.DataFrame]:
    dist_bins = [0, 6, 11, 16.5, 25, 35, 120]
    binned = df.assign(distance_band=pd.cut(df["distance"], bins=dist_bins))
    return {
        "zone_3": summarize(df, "zone_3", big_chance).reindex(ZONE3_ORDER),
        "zone": summarize(df, "zone", big_chance).reindex(ZONE_ORDER),
        "distance_band": summarize(binned, "distance_band", big_chance),
    }


def shot_map_figure(df: pd.DataFrame, pitch: dict):
    """Visualisation obligatoire 1 : carte des tirs. Taille et couleur = xG, étoile rouge = but."""
    fig, ax = plt.subplots(figsize=(9, 7.5))
    draw_half_pitch(ax, pitch)
    lx, ly = shot_coordinates(df["x"], df["y"], pitch)
    sc = ax.scatter(lx, ly, c=df["understat_xg"], s=10 + 220 * df["understat_xg"], cmap="viridis",
                    alpha=0.65, edgecolors="none", vmin=0, vmax=0.8)
    goals = df["is_goal"] == 1
    ax.scatter(lx[goals], ly[goals], marker="*", s=60, facecolors="none", edgecolors=RED, linewidths=0.9, label="but")
    fig.colorbar(sc, ax=ax, shrink=0.7, label="xG Understat")
    ax.legend(loc="lower left")
    ax.set_title(f"Carte des {len(df)} tirs de l'échantillon (taille et couleur = xG)")
    fig.tight_layout()
    return fig


def xg_heatmap_figure(df: pd.DataFrame, pitch: dict, gridsize: int, min_shots: int):
    """Carte de chaleur du xG MOYEN par case : où les tirs sont-ils les plus dangereux ?"""
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))
    lx, ly = shot_coordinates(df["x"], df["y"], pitch)
    extent = (-pitch["width_m"] / 2, pitch["width_m"] / 2, 0, pitch["length_m"] / 2)
    draw_half_pitch(axes[0], pitch)
    hb = axes[0].hexbin(lx, ly, gridsize=gridsize, extent=extent, cmap="Greens", mincnt=1)
    fig.colorbar(hb, ax=axes[0], shrink=0.7, label="nombre de tirs")
    axes[0].set_title("Densité des tirs")
    draw_half_pitch(axes[1], pitch)
    # reduce_C_function = moyenne ; mincnt évite d'afficher une case « dangereuse » à cause d'un seul tir.
    hb2 = axes[1].hexbin(lx, ly, C=df["understat_xg"], reduce_C_function=np.mean, gridsize=gridsize, extent=extent,
                         cmap="magma_r", mincnt=min_shots, vmin=0, vmax=0.5)
    fig.colorbar(hb2, ax=axes[1], shrink=0.7, label="xG moyen")
    axes[1].set_title(f"xG moyen par case (≥ {min_shots} tirs)")
    for ax in axes:
        ax.set_ylim(pitch["length_m"] / 2 * 0.75, -3)  # on coupe le milieu de terrain : quasiment aucun tir
    fig.tight_layout()
    return fig


def distance_figure(df: pd.DataFrame, spatial: dict[str, pd.DataFrame]):
    fig, axes = plt.subplots(1, 2, figsize=(14, 4.5))
    z = spatial["zone_3"]
    axes[0].bar(z.index, z["xg_mean"], color=[GREEN, AMBER, RED])
    for i, (m, n) in enumerate(zip(z["xg_mean"], z["shots"])):
        axes[0].text(i, m, f"{m:.3f}\n{n} tirs", ha="center", va="bottom", fontsize=9)
    axes[0].set_title("xG moyen par zone (proche / intermédiaire / éloignée)")
    axes[0].set_ylabel("xG moyen")
    axes[0].set_ylim(0, z["xg_mean"].max() * 1.3)
    axes[1].scatter(df["distance"], df["understat_xg"], s=8, alpha=0.35, color=BLUE)
    axes[1].set_xlabel("distance au but (m)")
    axes[1].set_ylabel("xG Understat")
    axes[1].set_title("xG selon la distance au but")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- B.1 analyse situationnelle
def situational_tables(df: pd.DataFrame, big_chance: float) -> dict[str, pd.DataFrame]:
    return {
        "situation": summarize(df, "situation", big_chance).sort_values("shots", ascending=False),
        "shot_type": summarize(df, "shot_type", big_chance).sort_values("shots", ascending=False),
        "last_action": summarize(df, "last_action", big_chance).sort_values("shots", ascending=False),
    }


def situation_count_figure(sit: pd.DataFrame):
    """Visualisation obligatoire 3 : nombre de tirs par situation."""
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(sit.index, sit["shots"], color=GREEN)
    for i, (n, p) in enumerate(zip(sit["shots"], sit["share_pct"])):
        ax.text(i, n, f"{n}\n({p:.1f} %)", ha="center", va="bottom", fontsize=9)
    ax.set_ylim(0, sit["shots"].max() * 1.2)
    ax.set_title("Nombre de tirs par situation de jeu")
    ax.set_ylabel("tirs")
    fig.tight_layout()
    return fig


def body_part_figure(df: pd.DataFrame):
    """Visualisation obligatoire 4 : xG moyen par partie du corps (avec intervalle de confiance à 95 %)."""
    fig, ax = plt.subplots(figsize=(9, 4.5))
    order = df.groupby("shot_type")["understat_xg"].mean().sort_values(ascending=False).index
    sns.barplot(data=df, x="shot_type", y="understat_xg", order=order, color=BLUE, errorbar=("ci", 95), seed=42, ax=ax)
    counts = df["shot_type"].value_counts()
    ax.set_xticks(range(len(order)), [f"{o}\n(n = {counts[o]})" for o in order])
    ax.set_title("xG moyen par partie du corps (barres : IC 95 % bootstrap)")
    ax.set_xlabel("")
    ax.set_ylabel("xG moyen")
    fig.tight_layout()
    return fig


def last_action_figure(la: pd.DataFrame, min_count: int = 15):
    fig, ax = plt.subplots(figsize=(11, 5))
    t = la[la["shots"] >= min_count].sort_values("xg_mean")
    ax.barh(t.index, t["xg_mean"], color=AMBER)
    for i, n in enumerate(t["shots"]):
        ax.text(t["xg_mean"].iloc[i], i, f" n = {n}", va="center", fontsize=8)
    ax.set_title(f"xG moyen selon l'action précédant le tir (actions avec ≥ {min_count} tirs)")
    ax.set_xlabel("xG moyen")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- B.2 distribution et corrélations
def xg_histogram_figure(df: pd.DataFrame, big_chance: float):
    """Visualisation obligatoire 2 : distribution du xG (échelle linéaire et logarithmique)."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 4.5))
    axes[0].hist(df["understat_xg"], bins=40, color=GREEN, edgecolor="white")
    axes[0].axvline(df["understat_xg"].mean(), color=RED, ls="--", label=f"moyenne {df['understat_xg'].mean():.3f}")
    axes[0].axvline(df["understat_xg"].median(), color=BLUE, ls="--", label=f"médiane {df['understat_xg'].median():.3f}")
    axes[0].axvline(big_chance, color=AMBER, ls=":", label=f"seuil grosse occasion ({big_chance})")
    axes[0].set_title("Distribution du xG")
    axes[0].set_xlabel("xG Understat")
    axes[0].legend()
    axes[1].hist(df["understat_xg"], bins=np.logspace(np.log10(df["understat_xg"].min()), 0, 40), color=BLUE, edgecolor="white")
    axes[1].set_xscale("log")
    axes[1].set_title("Même distribution, axe logarithmique")
    axes[1].set_xlabel("xG Understat (log)")
    fig.tight_layout()
    return fig


def correlation_tables(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    # Pearson : relations linéaires. Spearman : relations monotones (basé sur les rangs), plus adapté
    # à un xG très asymétrique et à une relation distance -> xG courbe.
    data = df[CORR_COLUMNS]
    return {"pearson": data.corr(method="pearson"), "spearman": data.corr(method="spearman")}


def correlation_figure(corr: dict[str, pd.DataFrame]):
    """Visualisation obligatoire 5 : matrice de corrélation des variables numériques."""
    fig, axes = plt.subplots(1, 2, figsize=(16, 6.5))
    mask = np.triu(np.ones_like(corr["pearson"], dtype=bool), k=1)
    for ax, (name, m) in zip(axes, corr.items()):
        sns.heatmap(m, mask=mask, annot=True, fmt=".2f", cmap="RdBu_r", vmin=-1, vmax=1, square=True, cbar_kws={"shrink": 0.7}, ax=ax)
        ax.set_title(f"Corrélation de {name.capitalize()}")
    fig.tight_layout()
    return fig


def angle_examples(pitch: dict) -> pd.DataFrame:
    """Vérification de l'angle sur des positions connues (exigence B.3 : « vérifié sur quelques exemples »).

    Contrôle indépendant de la formule fermée utilisée dans les features : on calcule séparément la
    direction vers chaque poteau (poteaux en dY = ±3,66 m sur la ligne de but) et on fait la différence
    des deux angles. Les deux méthodes doivent donner le même résultat.
    """
    from pitchgraph.features.geometry import angle, distance

    a = pitch["goal_width_m"] / 2
    cases = [
        ("point de penalty", 11.0, 0.0),
        ("ligne de but, entre les poteaux", 0.0, 1.0),
        ("ligne de but, hors des poteaux", 0.0, 10.0),
        ("coin de la surface de réparation", 16.5, 20.16),
        ("entrée de surface, dans l'axe", 25.0, 0.0),
        ("entrée de surface, décalé de 10 m", 25.0, 10.0),
        ("ligne médiane, dans l'axe", 52.5, 0.0),
    ]
    rows = []
    for label, dx, dy in cases:
        x = 1 - dx / pitch["length_m"]
        y = 0.5 + dy / pitch["width_m"]
        two_posts = np.degrees(np.arctan2(dy + a, dx) - np.arctan2(dy - a, dx))
        rows.append({"position": label, "dX (m)": dx, "dY (m)": dy,
                     "distance (m)": float(distance([x], [y], pitch)[0]),
                     "angle formule (°)": float(np.degrees(angle([x], [y], pitch)[0])),
                     "angle deux poteaux (°)": float(two_posts)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- orchestration
def run(cfg: Config) -> dict[str, str]:
    """Produit toutes les figures de la Phase B dans reports/figures/eda."""
    from pitchgraph.models.train import load_shots

    df = load_shots(cfg)
    e, pitch = cfg["eda"], cfg["pitch"]
    big = e["big_chance_xg"]
    spatial = spatial_tables(df, big)
    sit = situational_tables(df, big)
    figures = {
        "01_shot_map": shot_map_figure(df, pitch),
        "02_xg_histogram": xg_histogram_figure(df, big),
        "03_shots_by_situation": situation_count_figure(sit["situation"]),
        "04_xg_by_body_part": body_part_figure(df),
        "05_correlation_matrix": correlation_figure(correlation_tables(df)),
        "06_temporal": temporal_figure(df, e["minute_bin"]),
        "07_players": individual_figure(individual_tables(df, big, e["top_n"], e["min_player_shots"])["players"], e["top_n"], e["min_player_shots"]),
        "08_teams": team_figure(team_table(df, big)),
        "09_xg_heatmap": xg_heatmap_figure(df, pitch, e["hexbin_gridsize"], e["hexbin_min_shots"]),
        "10_distance_zones": distance_figure(df, spatial),
        "11_last_action": last_action_figure(sit["last_action"]),
    }
    out = cfg.path("eda_figures")
    paths = {}
    for name, fig in figures.items():
        path = out / f"{name}.png"
        fig.savefig(path, dpi=130, bbox_inches="tight")
        plt.close(fig)
        paths[name] = str(path.relative_to(cfg.root))
    return paths


def main() -> None:
    import matplotlib

    matplotlib.use("Agg")  # pas d'écran en ligne de commande
    parser = argparse.ArgumentParser(description="PitchGraph Phase B : figures de l'analyse exploratoire")
    parser.add_argument("--mode", choices=["course", "full"], default=None)
    parser.add_argument("--config", default=None)
    args = parser.parse_args()
    paths = run(load_config(args.config, mode=args.mode))
    print(f"{len(paths)} figures écrites dans {load_config(args.config).path('eda_figures')}")


if __name__ == "__main__":
    main()
