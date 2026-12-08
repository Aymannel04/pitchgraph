"""Textes des huit requêtes C2, partagés avec le fichier lisible dans Neo4j Browser."""

from pathlib import Path

from pitchgraph.graph.nx_backend import QUERY_NAMES


def load_queries(text):
    queries, name, lines = {}, None, []
    for line in text.splitlines():
        if line.startswith("// ") and line[3:].strip() in QUERY_NAMES:
            if name is not None:
                queries[name] = "\n".join(lines).strip().removesuffix(";")
            name, lines = line[3:].strip(), []
        elif name is not None:
            lines.append(line)
    if name is not None:
        queries[name] = "\n".join(lines).strip().removesuffix(";")
    if set(queries) != set(QUERY_NAMES) or not all(queries.values()):
        raise ValueError("Le fichier Cypher doit contenir les huit requêtes C2")
    return queries


CYPHER = load_queries(Path(__file__).with_name("queries.cypher").read_text(encoding="utf-8"))
