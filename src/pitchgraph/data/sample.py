from __future__ import annotations

import numpy as np
import pandas as pd


def sample_matches(shots: pd.DataFrame, target: int, seed: int, min_shots: int, max_shots: int) -> tuple[pd.DataFrame, dict]:
    per_match = shots.groupby("fixture_id").size()
    teams_by_match = shots.groupby("fixture_id")["team"].unique()
    all_teams = set(shots["team"].unique())

    # On tire des matchs entiers et non des tirs isolés : chaque match reste complet,
    # ce qui permet le split train/test par match et le calcul du score au moment du tir.
    rng = np.random.default_rng(seed)
    order = rng.permutation(per_match.index.to_numpy())

    chosen: list[int] = []
    total = 0
    for fid in order:
        if total >= target:
            break
        chosen.append(int(fid))
        total += int(per_match[fid])

    # Garantie de diversité : si une équipe manque, on ajoute le prochain match (dans le même ordre aléatoire) qui la contient.
    covered = set().union(*(set(teams_by_match[f]) for f in chosen))
    for fid in order:
        missing = all_teams - covered
        if not missing:
            break
        if int(fid) not in chosen and missing & set(teams_by_match[fid]):
            chosen.append(int(fid))
            total += int(per_match[fid])
            covered |= set(teams_by_match[fid])

    sample = shots[shots["fixture_id"].isin(chosen)].copy()
    if not min_shots <= len(sample) <= max_shots:
        raise ValueError(f"échantillon de {len(sample)} tirs hors de [{min_shots}, {max_shots}]")

    info = {
        "method": "matchs entiers tirés au hasard jusqu'à atteindre la cible, couverture des équipes garantie",
        "seed": seed,
        "target_shots": target,
        "shots": len(sample),
        "matches": int(sample["fixture_id"].nunique()),
        "teams": int(sample["team"].nunique()),
        "teams_total": len(all_teams),
        "players": int(sample["player_id"].nunique()),
        "fixture_ids": sorted(chosen),
    }
    return sample.reset_index(drop=True), info
