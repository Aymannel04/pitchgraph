"""Graphe de contributions et requêtes NetworkX, selon les contrats C1/C2."""

import networkx as nx
import pandas as pd

NODE_SPECS = {
    "players": ("Player", "player_id"), "teams": ("Team", "team_id"),
    "matches": ("Match", "fixture_id"), "shots": ("Shot", "shot_id"),
    "situations": ("Situation", "name"), "zones": ("Zone", "name"),
}
EDGE_SPECS = {
    "plays_for": ("PLAYS_FOR", "Player", "player_id", "Team", "team_id"),
    "participates_in": ("PARTICIPATES_IN", "Team", "team_id", "Match", "fixture_id"),
    "takes_shot": ("TAKES_SHOT", "Player", "player_id", "Shot", "shot_id"),
    "assists": ("ASSISTS", "Player", "player_id", "Shot", "shot_id"),
    "occurs_in": ("OCCURS_IN", "Shot", "shot_id", "Match", "fixture_id"),
    "has_situation": ("HAS_SITUATION", "Shot", "shot_id", "Situation", "situation"),
    "located_in": ("LOCATED_IN", "Shot", "shot_id", "Zone", "zone"),
    "assisted_to": ("ASSISTED_TO", "Player", "assister_id", "Player", "shooter_id"),
}
QUERY_COLUMNS = {
    "q1_top_shooters": ["player", "team", "shots"],
    "q2_top_xg": ["player", "team", "xg_total", "shots", "goals"],
    "q3_top_assisters": ["player", "team", "assists", "xg_assisted"],
    "q4_team_xg_mean": ["team", "shots", "xg_mean", "matches"],
    "q5_dangerous_zones": ["zone", "zone_3", "shots", "xg_mean", "xg_total", "goals"],
    "b1_duos": ["assister", "shooter", "shots", "xg"],
    "b2_over_under": ["player", "team", "goals", "xg_total", "goals_minus_xg"],
    "b3_team_situation": ["team", "situation", "shots", "xg_mean"],
}
QUERY_NAMES = list(QUERY_COLUMNS)


def node_id(label, value):
    # Le préfixe empêche une collision entre identifiants de joueurs, matchs et tirs.
    return f"{label}:{value}"


def build_nx_graph(tables) -> nx.MultiDiGraph:
    """Construit un graphe sans créer implicitement des nœuds orphelins."""
    graph = nx.MultiDiGraph()
    for table, (label, key) in NODE_SPECS.items():
        frame = tables[table]
        if frame[key].isna().any() or frame[key].duplicated().any():
            raise ValueError(f"Clé absente ou dupliquée : {table}.{key}")
        for row in frame.to_dict("records"):
            graph.add_node(node_id(label, row[key]), **row, label=label)
    for table, (kind, source_label, source_key, target_label, target_key) in EDGE_SPECS.items():
        seen = set()
        for row in tables[table].to_dict("records"):
            source = node_id(source_label, row[source_key])
            target = node_id(target_label, row[target_key])
            if source not in graph or target not in graph:
                raise ValueError(f"Relation orpheline dans {table} : {source} → {target}")
            if (source, target) in seen:
                raise ValueError(f"Relation dupliquée dans {table}")
            seen.add((source, target))
            graph.add_edge(source, target, key=kind, **row, type=kind)
    for ident, data in graph.nodes(data=True):
        if data["label"] == "Shot":
            for relation in ("OCCURS_IN", "HAS_SITUATION", "LOCATED_IN"):
                _one(graph, ident, relation)
            shooters = [s for s, _, edge in graph.in_edges(ident, data=True) if edge["type"] == "TAKES_SHOT"]
            if len(shooters) != 1:
                raise ValueError(f"{ident} doit avoir exactement un tireur")
    return graph


def _targets(graph, source, kind):
    return [target for _, target, data in graph.out_edges(source, data=True) if data["type"] == kind]


def _one(graph, source, kind):
    targets = _targets(graph, source, kind)
    if len(targets) != 1:
        raise ValueError(f"{source} doit avoir exactement une relation {kind}")
    return targets[0]


def run_nx_query(name, graph, limit=None) -> pd.DataFrame:
    """Calcule les huit requêtes à partir des nœuds et relations du graphe."""
    if name not in QUERY_COLUMNS:
        raise ValueError(f"Requête inconnue : {name}")
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 0):
        raise ValueError("limit doit être un entier positif ou nul")
    rows = []
    if name in {"q1_top_shooters", "q2_top_xg", "q3_top_assisters", "b2_over_under"}:
        relation = "ASSISTS" if name == "q3_top_assisters" else "TAKES_SHOT"
        for ident, player in graph.nodes(data=True):
            if player["label"] != "Player":
                continue
            shots = [graph.nodes[s] for s in _targets(graph, ident, relation)]
            if not shots:
                continue
            teams = sorted({graph.nodes[t]["name"] for t in _targets(graph, ident, "PLAYS_FOR")})
            xg = sum(s["understat_xg"] for s in shots)
            goals = sum(s["is_goal"] for s in shots)
            rows.append({"player": player["name"], "team": ", ".join(teams), "shots": len(shots),
                             "xg_total": xg, "goals": goals, "goals_minus_xg": goals-xg,
                             "assists": len(shots), "xg_assisted": xg})
    elif name == "b1_duos":
        for source, target, edge in graph.edges(data=True):
            if edge["type"] == "ASSISTED_TO":
                rows.append({"assister": graph.nodes[source]["name"], "shooter": graph.nodes[target]["name"],
                                 "shots": edge["n"], "xg": edge["xg"]})
    else:
        # L'équipe d'un tir vient du match et de son côté, jamais du club actuel du joueur.
        for ident, shot in graph.nodes(data=True):
            if shot["label"] != "Shot":
                continue
            if name == "q5_dangerous_zones":
                zone = graph.nodes[_one(graph, ident, "LOCATED_IN")]
                rows.append({"zone": zone["name"], "zone_3": zone["zone_3"], "xg": shot["understat_xg"], "goals": shot["is_goal"]})
            else:
                match = graph.nodes[_one(graph, ident, "OCCURS_IN")]
                situation = graph.nodes[_one(graph, ident, "HAS_SITUATION")]["name"]
                # C1 n'inclut pas side dans Shot : PLAYS_FOR seul est ambigu après transfert.
                shooter = [s for s, _, e in graph.in_edges(ident, data=True) if e["type"] == "TAKES_SHOT"]
                if len(shooter) != 1:
                    raise ValueError(f"Tireur ambigu pour {ident}")
                clubs = {graph.nodes[t]["name"] for t in _targets(graph, shooter[0], "PLAYS_FOR")}
                candidates = {shot["team"]} if "team" in shot else clubs & {match["home"], match["away"]}
                if len(candidates) != 1 or not candidates <= {match["home"], match["away"]}:
                    raise ValueError(f"Équipe du tir ambiguë pour {ident} : ajouter side à Shot dans le contrat C1")
                rows.append({"team": candidates.pop(), "fixture_id": match["fixture_id"], "situation": situation, "xg": shot["understat_xg"]})
        if rows:
            frame = pd.DataFrame(rows)
            if name == "q5_dangerous_zones":
                rows = frame.groupby(["zone", "zone_3"]).agg(
                    shots=("xg", "size"), xg_mean=("xg", "mean"), xg_total=("xg", "sum"), goals=("goals", "sum")
                ).reset_index().to_dict("records")
            elif name == "q4_team_xg_mean":
                rows = frame.groupby("team").agg(shots=("xg", "size"), xg_mean=("xg", "mean"),
                                                  matches=("fixture_id", "nunique")).reset_index().to_dict("records")
            else:
                rows = frame.groupby(["team", "situation"]).agg(
                    shots=("xg", "size"), xg_mean=("xg", "mean")
                ).reset_index().to_dict("records")
    frame = pd.DataFrame(rows, columns=QUERY_COLUMNS[name])
    return sort_result(name, frame, limit)


def sort_result(name, frame, limit=None):
    """Même ordre et départage des ex aequo, quel que soit le backend."""
    ordering = {
        "q1_top_shooters": (["shots", "player"], [False, True]),
        "q2_top_xg": (["xg_total", "player"], [False, True]),
        "q3_top_assisters": (["assists", "xg_assisted", "player"], [False, False, True]),
        "q4_team_xg_mean": (["xg_mean", "team"], [False, True]),
        "q5_dangerous_zones": (["xg_mean", "zone"], [False, True]),
        "b1_duos": (["xg", "assister", "shooter"], [False, True, True]),
        "b2_over_under": (["goals_minus_xg", "player"], [False, True]),
        "b3_team_situation": (["team", "shots", "situation"], [True, False, True]),
    }
    columns, ascending = ordering[name]
    frame = frame.sort_values(columns, ascending=ascending, kind="stable")
    if limit is not None and name not in {"q5_dangerous_zones", "b3_team_situation"}:
        frame = frame.head(limit)
    return frame.reset_index(drop=True)
