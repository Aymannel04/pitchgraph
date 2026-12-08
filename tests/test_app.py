"""Parcours Streamlit sur données synthétiques, sans modèle local ni serveur Neo4j."""

from pathlib import Path

import common
import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from test_graph_service import example_tables

from pitchgraph.config import load_config
from pitchgraph.features.geometry import add_geometry
from pitchgraph.graph import service
from pitchgraph.graph.nx_backend import QUERY_NAMES, build_nx_graph, run_nx_query
from pitchgraph.graph.service import extract_player_network

ROOT = Path(__file__).resolve().parents[1]


class ConstantModel:
    def predict(self, rows):
        return np.full(len(rows), .2)


@pytest.fixture
def app_data(monkeypatch, tmp_path):
    cfg = load_config()
    cfg.root = tmp_path
    cfg.data["app"]["heatmap_step_m"] = 10.
    shots = pd.DataFrame({
        "shot_id": [1, 2], "fixture_id": [1, 2], "player_id": [1, 2], "player": ["Alice", "Bob"],
        "team": ["A", "B"], "match": ["A - B", "B - A"], "minute": [20, 60], "half": [1, 2],
        "x": [.9, .7], "y": [.5, .4], "situation": ["OpenPlay", "Penalty"], "shot_type": ["RightFoot", "Head"],
        "last_action": ["Pass", "Unknown"], "understat_xg": [.2, .4], "is_goal": [0, 1], "result": ["SavedShot", "Goal"],
        "assisted_by": ["Bob", None],
    })
    shots = add_geometry(shots, cfg["pitch"])
    monkeypatch.setattr(common, "get_cfg", lambda: cfg)
    monkeypatch.setattr(common, "load_shots", lambda: shots.copy())
    monkeypatch.setattr(common, "load_model", lambda: ConstantModel())
    graph = build_nx_graph(example_tables())
    monkeypatch.setattr(service, "available_backend", lambda cfg: "networkx")
    monkeypatch.setattr(service, "run_query", lambda name, cfg, backend=None: run_nx_query(name, graph, cfg["graph"]["top_n"]))
    monkeypatch.setattr(service, "player_network", lambda cfg, player_name, backend=None: extract_player_network(graph, player_name, 9))
    return cfg, shots


def app_page(page):
    at = AppTest.from_file(str(ROOT / "app/Accueil.py"), default_timeout=30).run()
    assert not at.exception
    if page:
        at.switch_page(page).run()
    assert not at.exception
    return at


def test_home_dashboard_and_filters(app_data):
    at = app_page(None)
    assert [m.value for m in at.metric[:3]] == ["2", "2", "2"]
    at.switch_page("pages/1_Dashboard.py").run()
    assert not at.exception and at.dataframe[0].value.iloc[0]["Joueur"] == "Bob"
    at.multiselect(key="dashboard_teams").set_value(["A"]).run()
    assert not at.exception and at.metric[0].value == "1"
    assert at.dataframe[0].value.iloc[0]["Joueur"] == "Alice"
    at.multiselect(key="dashboard_players").set_value(["Alice"]).run()
    at.multiselect(key="dashboard_teams").set_value(["B"]).run()
    assert not at.exception and at.multiselect(key="dashboard_players").value == []
    assert at.dataframe[0].value.iloc[0]["Joueur"] == "Bob"


def test_analysis_combined_filters_and_empty_state(app_data):
    at = app_page("pages/2_Shot_Analysis.py")
    at.multiselect(key="analysis_teams").set_value(["A"]).run()
    assert at.metric[0].value == "1" and not at.exception
    at.multiselect(key="analysis_players").set_value(["Alice"]).run()
    at.multiselect(key="analysis_situations").set_value(["Penalty"]).run()
    assert not at.exception
    assert any("Aucun tir" in message.value for message in at.info)


def test_prediction_submit_and_heatmap(app_data):
    at = app_page("pages/3_xG_Prediction.py")
    at.button[0].click().run()
    assert not at.exception and at.metric[0].value == "0.200"
    at.button[1].click().run()
    assert not at.exception
    assert len(at.get("imgs")) + len(at.get("image")) > 0


def test_graph_all_queries_and_player_embed(app_data):
    at = app_page("pages/4_Knowledge_Graph.py")
    for name in QUERY_NAMES:
        at.selectbox(key="graph_query").set_value(name).run()
        assert not at.exception
        assert not at.dataframe[0].value.empty
    at.button[0].click().run()
    assert not at.exception
    assert len(at.get("iframe")) == 1


def test_missing_data_has_actionable_message(monkeypatch, tmp_path):
    cfg = load_config()
    cfg.root = tmp_path
    monkeypatch.setattr(common, "get_cfg", lambda: cfg)
    at = app_page(None)
    assert not at.metric
    assert any("pitchgraph.pipeline" in entry.value for entry in at.code)


def test_missing_model_has_actionable_message(app_data, monkeypatch):
    # Rétablir le chargeur réel sur un dossier temporaire sans .pkl.
    monkeypatch.undo()
    cfg = load_config()
    cfg.root = app_data[0].root
    monkeypatch.setattr(common, "get_cfg", lambda: cfg)
    monkeypatch.setattr(common, "load_shots", lambda: app_data[1])
    at = app_page("pages/3_xG_Prediction.py")
    assert any("pitchgraph.models.train" in entry.value for entry in at.code)
