"""Interface C2 : Neo4j si disponible, NetworkX en repli explicite."""

import os
import warnings

import networkx as nx
import pandas as pd
from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError, ServiceUnavailable

from pitchgraph.graph.nx_backend import NODE_SPECS, QUERY_COLUMNS, QUERY_NAMES, build_nx_graph, node_id, run_nx_query, sort_result


def _driver(cfg):
    # Variables d'environnement prioritaires, sinon fichier local ignoré par Git.
    secrets = {}
    path = cfg.root / cfg["graph"]["secrets_file"]
    if path.is_file():
        try:
            import tomllib
        except ModuleNotFoundError:  # Python 3.10, toujours pris en charge par le projet
            import tomli as tomllib
        with path.open("rb") as stream:
            secrets = tomllib.load(stream)
    user = os.getenv("NEO4J_USER", secrets.get("NEO4J_USER"))
    password = os.getenv("NEO4J_PASSWORD", secrets.get("NEO4J_PASSWORD"))
    if not user or not password:
        raise ServiceUnavailable("NEO4J_USER et NEO4J_PASSWORD non définis")
    uri = os.getenv("NEO4J_URI", secrets.get("NEO4J_URI", cfg["graph"]["neo4j_uri"]))
    return GraphDatabase.driver(uri, auth=(user, password),
                                connection_timeout=cfg["graph"]["connection_timeout_s"])


def available_backend(cfg) -> str:
    choice = cfg["graph"]["backend"]
    if choice not in {"auto", "neo4j", "networkx"}:
        raise ValueError("backend doit valoir auto, neo4j ou networkx")
    if choice == "networkx":
        return choice
    try:
        with _driver(cfg) as driver:
            driver.verify_connectivity()
        return "neo4j"
    except (ServiceUnavailable, Neo4jError, OSError) as exc:
        if choice == "neo4j":
            raise
        warnings.warn(f"Neo4j indisponible ; utilisation de NetworkX ({exc}).", stacklevel=2)
        return "networkx"


def load_graph(cfg):
    try:
        from pitchgraph.graph.tables import build_graph_tables
    except ModuleNotFoundError as exc:
        if exc.name != "pitchgraph.graph.tables":
            raise
        raise RuntimeError("Dépendance D1 manquante : graph/tables.py doit fournir build_graph_tables(cfg) selon C1.") from exc
    graph = build_nx_graph(build_graph_tables(cfg))
    # Le fichier des tirs tranche les cas de transferts ambigus du contrat C1.
    key = "course_file" if cfg["mode"] == "course" else "full_file"
    source = pd.read_csv(cfg.file("processed", key), usecols=["shot_id", "team"])
    for shot in source.itertuples(index=False):
        ident = f"Shot:{shot.shot_id}"
        if ident in graph:
            graph.nodes[ident]["team"] = shot.team
    return graph


def run_query(name: str, cfg, backend: str | None = None, limit: int | None = None) -> pd.DataFrame:
    if name not in QUERY_NAMES:
        raise ValueError(f"Requête inconnue : {name}")
    limit = cfg["graph"]["top_n"] if limit is None else limit
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
        raise ValueError("limit doit être un entier positif ou nul")
    selected = available_backend(cfg) if backend is None else backend
    if selected == "networkx":
        return run_nx_query(name, load_graph(cfg), limit)
    if selected != "neo4j":
        raise ValueError(f"Backend inconnu : {selected}")
    try:
        from pitchgraph.graph.cypher import CYPHER
    except ModuleNotFoundError as exc:
        raise RuntimeError("Dépendance D1 manquante : graph/cypher.py et CYPHER sont requis.") from exc
    with _driver(cfg) as driver:
        records, _, _ = driver.execute_query(CYPHER[name], limit=limit, database_=cfg["graph"]["neo4j_database"], routing_="r")
    frame = pd.DataFrame([r.data() for r in records], columns=QUERY_COLUMNS[name])
    return sort_result(name, frame, limit)


def _neo_graph(cfg):
    """Lecture des seuls labels C1 ; aucune écriture sur le serveur."""
    graph = nx.MultiDiGraph()
    specs = {label: key for label, key in NODE_SPECS.values()}
    with _driver(cfg) as driver:
        records, _, _ = driver.execute_query(
            "MATCH (n) WHERE any(label IN labels(n) WHERE label IN $labels) "
            "RETURN elementId(n) AS id, labels(n) AS labels, properties(n) AS props",
            labels=list(specs), database_=cfg["graph"]["neo4j_database"], routing_="r",
        )
        ids = {}
        for row in records:
            labels = set(row["labels"]) & set(specs)
            if len(labels) != 1:
                raise ValueError("Un nœud Neo4j doit avoir exactement un label C1")
            label = labels.pop()
            props = row["props"]
            ident = node_id(label, props[specs[label]])
            ids[row["id"]] = ident
            graph.add_node(ident, **props, label=label)
        records, _, _ = driver.execute_query(
            "MATCH (s)-[r]->(t) RETURN elementId(s) AS source, elementId(t) AS target, "
            "type(r) AS type, properties(r) AS props", database_=cfg["graph"]["neo4j_database"], routing_="r",
        )
        for row in records:
            if row["source"] in ids and row["target"] in ids:
                graph.add_edge(ids[row["source"]], ids[row["target"]], key=row["type"], **row["props"], type=row["type"])
    return graph


def player_network(cfg, player_name: str, backend: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sous-graphe borné d'un joueur ; mêmes identifiants sur les deux backends."""
    selected = available_backend(cfg) if backend is None else backend
    if selected not in {"networkx", "neo4j"}:
        raise ValueError(f"Backend inconnu : {selected}")
    graph = load_graph(cfg) if selected == "networkx" else _neo_graph(cfg)
    return extract_player_network(graph, player_name, cfg["graph"]["viz_max_nodes"])


def extract_player_network(graph, player_name, max_nodes):
    if max_nodes < 1:
        raise ValueError("max_nodes doit être supérieur à zéro")
    roots = sorted(n for n, d in graph.nodes(data=True) if d["label"] == "Player" and d["name"] == player_name)
    if len(roots) > 1:
        raise ValueError("Nom de joueur ambigu")
    keep, queue = set(roots), list(roots)
    # Parcours en largeur déterministe : le joueur, ses voisins, puis leur contexte.
    for current in queue:
        for neighbor in sorted(set(graph.successors(current)) | set(graph.predecessors(current))):
            if len(keep) >= max_nodes:
                break
            if neighbor not in keep:
                keep.add(neighbor)
                queue.append(neighbor)
    nodes = []
    for ident in sorted(keep):
        data = graph.nodes[ident]
        nodes.append({"id": ident, "label": data.get("name", str(data.get("shot_id", data.get("fixture_id", ident)))),
                          "type": data["label"]})
    edges = [{"source": s, "target": t, "type": e["type"]} for s, t, e in graph.subgraph(keep).edges(data=True)]
    edge_frame = pd.DataFrame(edges, columns=["source", "target", "type"])
    edge_frame = edge_frame.sort_values(["source", "target", "type"]).reset_index(drop=True)
    return pd.DataFrame(nodes, columns=["id", "label", "type"]), edge_frame
