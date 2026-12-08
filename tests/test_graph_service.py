"""Contrats D2 vérifiés sur des chiffres calculables à la main, sans serveur."""
import copy
import importlib.util
import os
import sys
from types import ModuleType

import pandas as pd
import pytest
from neo4j.exceptions import ServiceUnavailable

from pitchgraph.config import load_config
from pitchgraph.graph import service
from pitchgraph.graph.nx_backend import QUERY_COLUMNS, build_nx_graph, run_nx_query
from pitchgraph.graph.service import extract_player_network
from pitchgraph.graph.visualize import interactive_network, static_network


def example_tables():
    # Alice tire deux fois ; Bob ne tire jamais, mais prépare deux occasions.
    return {
        "players": pd.DataFrame([{"player_id": 1, "name": "Alice", "position": "F"},
                                 {"player_id": 2, "name": "Bob", "position": "M"}]),
        "teams": pd.DataFrame([{"team_id": "a", "name": "A"}, {"team_id": "b", "name": "B"}]),
        "matches": pd.DataFrame([{"fixture_id": 1, "home": "A", "away": "B"}]),
        "shots": pd.DataFrame([{"shot_id": 1, "understat_xg": .2, "is_goal": 0},
                               {"shot_id": 2, "understat_xg": .4, "is_goal": 1}]),
        "situations": pd.DataFrame([{"name": "OpenPlay"}]),
        "zones": pd.DataFrame([{"name": "central_box", "zone_3": "close"}]),
        "plays_for": pd.DataFrame([{"player_id": 1, "team_id": "a", "n_shots": 2, "n_assists": 0},
                                   {"player_id": 2, "team_id": "a", "n_shots": 0, "n_assists": 2}]),
        "participates_in": pd.DataFrame([{"team_id": "a", "fixture_id": 1, "side": "h", "goals": 1},
                                         {"team_id": "b", "fixture_id": 1, "side": "a", "goals": 0}]),
        "takes_shot": pd.DataFrame([{"player_id": 1, "shot_id": 1}, {"player_id": 1, "shot_id": 2}]),
        "assists": pd.DataFrame([{"player_id": 2, "shot_id": 1}, {"player_id": 2, "shot_id": 2}]),
        "occurs_in": pd.DataFrame([{"shot_id": 1, "fixture_id": 1}, {"shot_id": 2, "fixture_id": 1}]),
        "has_situation": pd.DataFrame([{"shot_id": 1, "situation": "OpenPlay"}, {"shot_id": 2, "situation": "OpenPlay"}]),
        "located_in": pd.DataFrame([{"shot_id": 1, "zone": "central_box"}, {"shot_id": 2, "zone": "central_box"}]),
        "assisted_to": pd.DataFrame([{"assister_id": 2, "shooter_id": 1, "n": 2, "xg": .6}]),
    }


@pytest.fixture
def graph():
    return build_nx_graph(example_tables())


@pytest.mark.parametrize("name, expected", [
    ("q1_top_shooters", {"player": "Alice", "team": "A", "shots": 2}),
    ("q2_top_xg", {"player": "Alice", "team": "A", "shots": 2, "xg_total": .6, "goals": 1}),
    ("q3_top_assisters", {"player": "Bob", "team": "A", "assists": 2, "xg_assisted": .6}),
    ("q4_team_xg_mean", {"team": "A", "shots": 2, "xg_mean": .3, "matches": 1}),
    ("q5_dangerous_zones", {"zone": "central_box", "zone_3": "close", "shots": 2, "xg_mean": .3, "xg_total": .6, "goals": 1}),
    ("b1_duos", {"assister": "Bob", "shooter": "Alice", "shots": 2, "xg": .6}),
    ("b2_over_under", {"player": "Alice", "team": "A", "goals": 1, "xg_total": .6, "goals_minus_xg": .4}),
    ("b3_team_situation", {"team": "A", "situation": "OpenPlay", "shots": 2, "xg_mean": .3}),
])
def test_queries_hand_computed(graph, name, expected):
    result = run_nx_query(name, graph)
    assert list(result) == QUERY_COLUMNS[name]
    assert len(result) == 1
    for key, value in expected.items():
        actual = result.iloc[0][key]
        assert actual == (pytest.approx(value) if isinstance(value, float) else value)


def test_namespaced_ids_parallel_relations_and_no_orphans(graph):
    assert "Player:1" in graph and "Shot:1" in graph and "Match:1" in graph
    assert graph.number_of_nodes() == 9
    tables = example_tables()
    tables["assists"].loc[0, "player_id"] = 999
    with pytest.raises(ValueError, match="orpheline"):
        build_nx_graph(tables)
    tables = example_tables()
    tables["players"] = pd.concat([tables["players"], tables["players"].head(1)])
    with pytest.raises(ValueError, match="dupliqu"):
        build_nx_graph(tables)


def test_transfer_ambiguity_never_silently_assigns_wrong_team(graph):
    graph.add_edge("Player:1", "Team:b", type="PLAYS_FOR")
    with pytest.raises(ValueError, match="ambigu"):
        run_nx_query("q4_team_xg_mean", graph)
    graph.nodes["Shot:1"]["team"] = "A"
    graph.nodes["Shot:2"]["team"] = "B"
    assert set(run_nx_query("q4_team_xg_mean", graph).team) == {"A", "B"}


def test_limits_empty_and_invalid_queries(graph):
    for name in QUERY_COLUMNS:
        empty = run_nx_query(name, graph.__class__())
        assert list(empty) == QUERY_COLUMNS[name] and empty.empty
    assert run_nx_query("q1_top_shooters", graph, 0).empty
    assert not run_nx_query("q5_dangerous_zones", graph, 0).empty
    assert not run_nx_query("b3_team_situation", graph, 0).empty
    with pytest.raises(ValueError):
        run_nx_query("bad", graph)
    with pytest.raises(ValueError):
        run_nx_query("q1_top_shooters", graph, -1)


def test_network_is_bounded_deterministic_and_handles_unknown(graph):
    nodes, edges = extract_player_network(graph, "Alice", 3)
    assert len(nodes) == 3 and "Player:1" in set(nodes.id)
    assert set(edges.source) | set(edges.target) <= set(nodes.id)
    assert extract_player_network(graph, "Nobody", 3)[0].empty
    pd.testing.assert_frame_equal(nodes, extract_player_network(graph, "Alice", 3)[0])


def test_service_fallback_and_explicit_failure(monkeypatch, graph):
    cfg = copy.deepcopy(load_config())
    def unavailable(cfg):
        raise ServiceUnavailable("test hors connexion")
    monkeypatch.setattr(service, "_driver", unavailable)
    with pytest.warns(UserWarning, match="NetworkX"):
        assert service.available_backend(cfg) == "networkx"
    cfg.data["graph"]["backend"] = "neo4j"
    with pytest.raises(ServiceUnavailable):
        service.available_backend(cfg)
    monkeypatch.setattr(service, "load_graph", lambda cfg: graph)
    assert service.run_query("q1_top_shooters", cfg, backend="networkx").iloc[0].player == "Alice"
    assert len(service.player_network(cfg, "Alice", backend="networkx")[0]) == 9


def test_visual_exports(graph, tmp_path):
    nodes, edges = extract_player_network(graph, "Alice", 9)
    html = interactive_network(nodes, edges, tmp_path / "graph.html")
    png = static_network(nodes, edges, tmp_path / "graph.png", seed=42)
    assert "Alice" in html.read_text(encoding="utf-8")
    assert png.stat().st_size > 0


def test_load_graph_uses_historical_team_from_csv(monkeypatch, tmp_path):
    cfg = copy.deepcopy(load_config())
    cfg.root = tmp_path
    module = ModuleType("pitchgraph.graph.tables")
    module.build_graph_tables = lambda cfg: example_tables()
    monkeypatch.setitem(sys.modules, module.__name__, module)
    pd.DataFrame({"shot_id": [1, 2], "team": ["A", "A"]}).to_csv(cfg.file("processed", "course_file"), index=False)
    graph = service.load_graph(cfg)
    assert graph.nodes["Shot:1"]["team"] == "A"
    assert service.run_query("q4_team_xg_mean", cfg, backend="networkx").iloc[0].shots == 2


def test_duplicate_relationship_and_missing_context_rejected():
    tables = example_tables()
    tables["assists"] = pd.concat([tables["assists"], tables["assists"].head(1)])
    with pytest.raises(ValueError, match="Relation dupliqu"):
        build_nx_graph(tables)
    tables = example_tables()
    tables["occurs_in"] = tables["occurs_in"].iloc[:1]
    with pytest.raises(ValueError, match="OCCURS_IN"):
        build_nx_graph(tables)


def test_neo4j_parity_optional():
    # Activer après import D1 dans une base de test dédiée contenant les mêmes tables.
    if os.getenv("PITCHGRAPH_TEST_NEO4J") != "1":
        pytest.skip("Parité Neo4j optionnelle : définir PITCHGRAPH_TEST_NEO4J=1 après livraison D1")
    if importlib.util.find_spec("pitchgraph.graph.tables") is None or importlib.util.find_spec("pitchgraph.graph.cypher") is None:
        pytest.skip("Lots tables et Cypher D1 absents")
    cfg = load_config()
    for name in QUERY_COLUMNS:
        expected = service.run_query(name, cfg, backend="networkx")
        actual = service.run_query(name, cfg, backend="neo4j")
        pd.testing.assert_frame_equal(actual, expected, check_dtype=False, atol=1e-10, rtol=1e-10)
    expected_nodes, expected_edges = service.player_network(cfg, cfg["graph"]["example_player"], backend="networkx")
    actual_nodes, actual_edges = service.player_network(cfg, cfg["graph"]["example_player"], backend="neo4j")
    pd.testing.assert_frame_equal(actual_nodes, expected_nodes)
    pd.testing.assert_frame_equal(actual_edges, expected_edges)
