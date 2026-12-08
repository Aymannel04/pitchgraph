"""Exécution des huit requêtes et comparaison des backends sur les données réelles."""

import argparse
import json
from datetime import datetime, timezone

import pandas as pd

from pitchgraph.config import load_config
from pitchgraph.graph.nx_backend import QUERY_NAMES
from pitchgraph.graph.service import run_query


def compare_backends(cfg):
    report = {"verified_at": datetime.now(timezone.utc).isoformat(), "mode": cfg["mode"], "queries": {}}
    limit = cfg["graph"]["parity_limit"]
    for name in QUERY_NAMES:
        expected = run_query(name, cfg, backend="networkx", limit=limit)
        actual = run_query(name, cfg, backend="neo4j", limit=limit)
        pd.testing.assert_frame_equal(actual, expected, check_dtype=False, atol=1e-10, rtol=1e-10)
        report["queries"][name] = {"rows": len(actual), "matches_networkx": True}
    report["all_match"] = True
    path = cfg.path("reports") / cfg["graph"]["validation_report"]
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description="Requêtes cognitives PitchGraph")
    parser.add_argument("--backend", choices=["neo4j", "networkx", "auto"], default="auto")
    parser.add_argument("--verify", action="store_true", help="Comparer les résultats Neo4j et NetworkX")
    parser.add_argument("--config")
    args = parser.parse_args()
    cfg = load_config(args.config)
    if args.verify:
        report = compare_backends(cfg)
        for name, result in report["queries"].items():
            print(f"{name}: {result['rows']} lignes — résultats identiques")
    else:
        backend = None if args.backend == "auto" else args.backend
        for name in QUERY_NAMES:
            print(f"\n{name}")
            print(run_query(name, cfg, backend=backend).to_string(index=False))


if __name__ == "__main__":
    main()
