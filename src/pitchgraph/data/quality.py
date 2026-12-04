from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


def _table(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines)


def _share(series: pd.Series) -> pd.Series:
    return (series.value_counts(normalize=True) * 100).round(1)


def exploration(raw_shots: pd.DataFrame) -> dict:
    return {
        "shots": len(raw_shots),
        "players": int(raw_shots["player_id"].nunique()),
        "matches": int(raw_shots["fixture_id"].nunique()),
        "situations": sorted(raw_shots["situation"].dropna().unique().tolist()),
        "xg_min": float(raw_shots["understat_xg"].min()),
        "xg_max": float(raw_shots["understat_xg"].max()),
        "missing": {k: int(v) for k, v in raw_shots.isna().sum().items() if v > 0},
    }


def write_report(path_md: Path, path_json: Path, ctx: dict) -> None:
    exp = ctx["exploration"]
    full: pd.DataFrame = ctx["full"]
    final: pd.DataFrame = ctx["final"]
    lines = [
        "# Rapport de qualité des données",
        "",
        f"Généré le {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} · mode `{ctx['mode']}` · graine {ctx['seed']}",
        "",
        "## 1. Sources",
        "",
        "Statistiques Understat, distribuées au format CSV par xGTables (distributeur indépendant, non officiel).",
        "",
        _table(pd.DataFrame([{"fichier": k, "lignes": v.get("rows"), "téléchargé": v.get("downloaded_at"), "url": v.get("url"), "sha256": v.get("sha256", "")[:12]} for k, v in ctx["download_log"].items()])),
        "",
        "## 2. Exploration initiale (questions A.2)",
        "",
        f"- Tirs disponibles : **{exp['shots']}**",
        f"- Joueurs ayant tiré : **{exp['players']}**",
        f"- Matchs représentés : **{exp['matches']}**",
        f"- Situations de jeu : {', '.join(exp['situations'])}",
        f"- xG minimal : {exp['xg_min']:.4f} · xG maximal : {exp['xg_max']:.4f}",
        "- Valeurs manquantes : " + (", ".join(f"`{k}` = {v}" for k, v in exp["missing"].items()) or "aucune"),
        "",
        "## 3. Nettoyage",
        "",
        _table(pd.DataFrame(ctx["clean_log"])),
        "",
        "Traitement des valeurs manquantes :",
        "",
        "- `assisted_by` absent : tir sans passeur identifié. C'est une information, pas une erreur : conservé, `has_assist = False`.",
        f"- `last_action` absent : remplacé par la catégorie `{ctx['unknown']}` pour ne perdre aucun tir.",
        "- Les buts contre son camp (`OwnGoal`) ne sont pas des tirs : exclus de l'analyse et du modèle, mais utilisés pour reconstituer le score.",
        "",
        "## 4. Jointures",
        "",
        f"- Tirs sans match correspondant : {ctx['join']['shots_without_match']}",
        f"- Scores reconstitués depuis les tirs identiques à `fixtures.csv` : {ctx['score_match'] * 100:.1f} %",
        f"- Passes décisives : {ctx['assists']['assists_total']}, rattachées à un `player_id` : {ctx['assists']['assists_resolved']}",
        "- Passeurs non résolus : " + (", ".join(ctx["assists"]["assists_unresolved_names"]) or "aucun"),
        f"- Joueurs ayant changé de club en cours de saison : {ctx['transfers']}",
        "",
        "## 5. Échantillon",
        "",
    ]
    if ctx["sample"]:
        s = ctx["sample"]
        lines += [
            f"- Méthode : {s['method']} (graine {s['seed']}, cible {s['target_shots']} tirs)",
            f"- Résultat : **{s['shots']} tirs**, {s['matches']} matchs, {s['teams']}/{s['teams_total']} équipes, {s['players']} joueurs",
            "",
            "Diversité : répartition (%) dans l'échantillon comparée à la saison complète.",
            "",
        ]
        for col in ["situation", "shot_type", "zone", "game_state"]:
            comp = pd.DataFrame({"saison": _share(full[col]), "échantillon": _share(final[col])}).fillna(0).reset_index().rename(columns={"index": col})
            lines += [f"**{col}**", "", _table(comp), ""]
        comp = pd.DataFrame({"saison": full["understat_xg"].describe().round(4), "échantillon": final["understat_xg"].describe().round(4)}).reset_index().rename(columns={"index": "xG"})
        lines += ["**understat_xg**", "", _table(comp), ""]
    else:
        lines += ["Mode `full` : saison complète, pas d'échantillonnage.", ""]
    lines += [
        "## 6. Fichier produit",
        "",
        f"- `{ctx['output']}` : {len(final)} lignes, {final.shape[1]} colonnes",
        f"- Colonnes : {', '.join(f'`{c}`' for c in final.columns)}",
        "",
    ]
    path_md.write_text("\n".join(lines), encoding="utf-8")
    payload = {k: v for k, v in ctx.items() if k not in {"full", "final"}}
    path_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
