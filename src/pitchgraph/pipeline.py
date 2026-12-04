from __future__ import annotations

import argparse

import pandas as pd

from pitchgraph.config import Config, load_config
from pitchgraph.data.clean import clean_fixtures, clean_players, clean_shots
from pitchgraph.data.download import download_all
from pitchgraph.data.join import attach_matches, player_directory, resolve_assisters, score_check
from pitchgraph.data.quality import exploration, write_report
from pitchgraph.data.sample import sample_matches
from pitchgraph.features.build import build_features


def run(cfg: Config, force_download: bool = False) -> pd.DataFrame:
    # Orchestration : collecte -> nettoyage -> jointure -> features -> échantillon -> rapport qualité.
    log = download_all(cfg, force=force_download)
    raw_dir = cfg.path("raw")
    raw_shots = pd.read_csv(raw_dir / "shots.csv")
    raw_fixtures = pd.read_csv(raw_dir / "fixtures.csv")
    raw_players = pd.read_csv(raw_dir / "players.csv")
    print(f"[1/5] collecte : {len(raw_shots)} tirs, {len(raw_fixtures)} matchs, {len(raw_players)} joueurs")

    unknown = cfg["cleaning"]["unknown_label"]
    shots, own_goals, clean_log = clean_shots(raw_shots, cfg["cleaning"]["max_minute"], unknown)
    fixtures = clean_fixtures(raw_fixtures)
    players = clean_players(raw_players)
    print(f"[2/5] nettoyage : {len(shots)} tirs retenus, {len(own_goals)} buts contre son camp séparés")

    shots, join_info = attach_matches(shots, fixtures)
    by_team, by_name = player_directory(shots, players)
    shots, assist_info = resolve_assisters(shots, by_team, by_name)
    match_rate = score_check(shots, own_goals, fixtures)
    print(f"[3/5] jointure : scores reconstitués {match_rate * 100:.1f} %, passeurs rattachés {assist_info['assists_resolved']}/{assist_info['assists_total']}")

    # Les features sont calculées sur la saison complète AVANT l'échantillonnage pour que le score au moment du tir soit exact.
    full = build_features(shots, own_goals, cfg["pitch"])
    full.to_csv(cfg.file("interim", "interim_file"), index=False)
    own_goals.to_csv(cfg.file("interim", "own_goals_file"), index=False)
    print(f"[4/5] features : {full.shape[1]} colonnes")

    if cfg["mode"] == "course":
        s = cfg["sample"]
        final, sample_info = sample_matches(full, s["target_shots"], cfg["seed"], s["min_shots"], s["max_shots"])
        output = cfg.file("processed", "course_file")
    else:
        final, sample_info = full, None
        output = cfg.file("processed", "full_file")
    final.to_csv(output, index=False)
    print(f"[5/5] sortie : {output.relative_to(cfg.root)} ({len(final)} tirs)")

    suffix = "" if cfg["mode"] == "course" else "_full"
    report_md = cfg.path("reports") / cfg["outputs"]["quality_report"].replace(".md", f"{suffix}.md")
    report_json = cfg.path("reports") / cfg["outputs"]["quality_json"].replace(".json", f"{suffix}.json")
    write_report(
        report_md,
        report_json,
        {
            "mode": cfg["mode"],
            "seed": cfg["seed"],
            "unknown": unknown,
            "download_log": log,
            "exploration": exploration(raw_shots),
            "clean_log": clean_log,
            "join": join_info,
            "assists": assist_info,
            "score_match": match_rate,
            "transfers": int((players["n_clubs"] > 1).sum()),
            "sample": sample_info,
            "output": str(output.relative_to(cfg.root)).replace("\\", "/"),
            "full": full,
            "final": final,
        },
    )
    print(f"rapport : {report_md.relative_to(cfg.root)}")
    return final


def main() -> None:
    parser = argparse.ArgumentParser(description="PitchGraph : collecte, nettoyage, features et échantillon")
    parser.add_argument("--mode", choices=["course", "full"], default=None)
    parser.add_argument("--config", default=None)
    parser.add_argument("--force-download", action="store_true")
    args = parser.parse_args()
    cfg = load_config(args.config, mode=args.mode)
    run(cfg, force_download=args.force_download)


if __name__ == "__main__":
    main()
