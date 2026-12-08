"""Exports interactifs et statiques des sous-graphes de contributions."""

from html import escape

import networkx as nx
from matplotlib.figure import Figure
from pyvis.network import Network


def network_html(nodes, edges):
    """HTML en mémoire : évite le partage d'un fichier mutable entre sessions web."""
    net = Network(directed=True, cdn_resources="in_line")
    for row in nodes.itertuples(index=False):
        net.add_node(row.id, label=str(row.label), title=escape(f"{row.type} : {row.label}"), group=row.type)
    for row in edges.itertuples(index=False):
        net.add_edge(row.source, row.target, title=escape(str(row.type)), label=row.type)
    return "\n".join(line.rstrip() for line in net.generate_html().splitlines()).rstrip() + "\n"


def interactive_network(nodes, edges, path):
    """HTML autonome : ressources intégrées, ouverture possible hors connexion."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(network_html(nodes, edges), encoding="utf-8")
    return path


def static_network(nodes, edges, path, seed):
    """Figure reproductible pour le rapport ; la graine vient de config.yaml."""
    graph = nx.DiGraph()
    graph.add_nodes_from((r.id, {"label": f"{r.type}\n{r.label}", "type": r.type}) for r in nodes.itertuples(index=False))
    for row in edges.itertuples(index=False):
        if graph.has_edge(row.source, row.target):
            graph[row.source][row.target]["label"] += ", " + row.type
        else:
            graph.add_edge(row.source, row.target, label=row.type)
    fig = Figure(figsize=(14, 10))
    ax = fig.subplots()
    if graph:
        # Le cercle évite de superposer les relations entre joueurs d'un même type.
        pos = nx.circular_layout(graph) if len(graph) <= 20 else nx.spring_layout(graph, seed=seed)
        nx.draw_networkx(graph, pos, labels=nx.get_node_attributes(graph, "label"), ax=ax, font_size=8,
                         node_color="#c8e6c9", node_size=1400, arrows=True, arrowsize=18)
        nx.draw_networkx_edge_labels(graph, pos, edge_labels=nx.get_edge_attributes(graph, "label"), ax=ax, font_size=6)
    ax.set_title("Sous-graphe de contributions aux occasions")
    ax.axis("off")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight", dpi=150)
    return path
