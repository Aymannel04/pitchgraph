"""Contrôles d'import sans serveur : validation avant écriture et sérialisation."""

from datetime import datetime
from unittest.mock import MagicMock

import pandas as pd
import pytest

from pitchgraph.config import load_config
from pitchgraph.graph import queries
from pitchgraph.graph.cypher import CYPHER, load_queries
from pitchgraph.graph.import_neo4j import import_tables, records
from pitchgraph.graph.nx_backend import EDGE_SPECS, NODE_SPECS, QUERY_NAMES
from pitchgraph.graph.queries import compare_backends


def empty_tables():
    tables = {name: pd.DataFrame(columns=[key]) for name, (_, key) in NODE_SPECS.items()}
    tables.update({name: pd.DataFrame(columns=[spec[2], spec[4]]) for name, spec in EDGE_SPECS.items()})
    return tables


def test_records_support_dates_missing_and_integer_ids():
    frame = pd.DataFrame({"id": pd.Series([1, 2], dtype="Int64"),
                          "date": [datetime(2025, 1, 1), pd.NaT], "xg": [.2, float("nan")]})
    assert records(frame) == [{"id": 1, "date": "2025-01-01T00:00:00", "xg": .2},
                              {"id": 2, "date": None, "xg": None}]


def test_invalid_tables_never_open_database_session():
    tables = empty_tables()
    tables["players"] = pd.DataFrame({"player_id": [1, 1]})
    driver = MagicMock()
    with pytest.raises(ValueError, match="dupliqu"):
        import_tables(driver, load_config(), tables)
    driver.session.assert_not_called()


def test_invalid_batch_size_never_opens_database_session():
    cfg = load_config()
    cfg.data["graph"]["batch_size"] = 0
    driver = MagicMock()
    with pytest.raises(ValueError, match="batch_size"):
        import_tables(driver, cfg, empty_tables())
    driver.session.assert_not_called()


def test_volume_mismatch_raises_inside_write_transaction():
    tables = empty_tables()
    driver = MagicMock()
    session = driver.session.return_value.__enter__.return_value
    tx = MagicMock()
    tx.run.return_value.single.return_value = {"n": 1}
    session.execute_write.side_effect = lambda callback: callback(tx)
    with pytest.raises(ValueError, match="Volumes inattendus"):
        import_tables(driver, load_config(), tables)
    assert session.run.call_count == len(NODE_SPECS)
    assert all("IF NOT EXISTS" in args.args[0] for args in session.run.call_args_list)


def test_queries_are_complete_read_only_and_respect_limits():
    assert list(CYPHER) == QUERY_NAMES
    for name, query in CYPHER.items():
        statements = "\n".join(line for line in query.splitlines() if not line.startswith("//"))
        assert not any(word in statements.upper().split() for word in ["CREATE", "DELETE", "SET", "MERGE", "REMOVE"])
        assert ("LIMIT $limit" in query) == (name not in {"q5_dangerous_zones", "b3_team_situation"})
    with pytest.raises(ValueError):
        load_queries("// q1_top_shooters\nRETURN 1")


def test_failed_comparison_does_not_publish_success_report(monkeypatch, tmp_path):
    cfg = load_config()
    cfg.root = tmp_path
    monkeypatch.setattr(queries, "run_query", lambda name, cfg, backend, limit: pd.DataFrame({"x": [backend]}))
    with pytest.raises(AssertionError):
        compare_backends(cfg)
    assert not (tmp_path / cfg["paths"]["reports"] / cfg["graph"]["validation_report"]).exists()
