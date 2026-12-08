"""Import C1 relançable : contraintes, MERGE, lots et contrôle des volumes."""

import argparse
from datetime import date, datetime

import pandas as pd

from pitchgraph.config import load_config
from pitchgraph.graph.nx_backend import EDGE_SPECS, NODE_SPECS, build_nx_graph
from pitchgraph.graph.service import _driver
from pitchgraph.graph.tables import build_graph_tables


def records(frame):
    """Conversion en types natifs acceptés par Bolt, sans exposer les secrets."""
    def native(value):
        if pd.isna(value):
            return None
        if isinstance(value, (pd.Timestamp, datetime, date)):
            return value.isoformat()
        return value.item() if hasattr(value, "item") else value
    return [{key: native(value) for key, value in row.items()} for row in frame.to_dict("records")]


def import_tables(driver, cfg, tables):
    """Une transaction pour les données : un échec ne laisse pas un import partiel.

    Les contraintes de schéma sont installées séparément. MERGE ne supprime aucun
    ancien nœud : une base contenant un autre échantillon est signalée par les volumes.
    """
    build_nx_graph(tables)  # contrôle des clés, relations et cardinalités AVANT toute écriture
    batch_size = cfg["graph"]["batch_size"]
    if not isinstance(batch_size, int) or isinstance(batch_size, bool) or batch_size < 1:
        raise ValueError("graph.batch_size doit être un entier strictement positif")
    with driver.session(database=cfg["graph"]["neo4j_database"]) as session:
        for label, key in NODE_SPECS.values():
            session.run(f"CREATE CONSTRAINT pg_{label}_{key} IF NOT EXISTS FOR (n:{label}) REQUIRE n.{key} IS UNIQUE").consume()

        def write(tx):
            for table, (label, key) in NODE_SPECS.items():
                rows = records(tables[table])
                query = f"UNWIND $rows AS row MERGE (n:{label} {{{key}: row.{key}}}) SET n += row"
                for start in range(0, len(rows), batch_size):
                    tx.run(query, rows=rows[start:start + batch_size]).consume()
            for table, (kind, source_label, source_key, target_label, target_key) in EDGE_SPECS.items():
                source_id = next(key for label, key in NODE_SPECS.values() if label == source_label)
                target_id = next(key for label, key in NODE_SPECS.values() if label == target_label)
                query = (
                    f"UNWIND $rows AS row MATCH (s:{source_label} {{{source_id}: row.{source_key}}}) "
                    f"MATCH (t:{target_label} {{{target_id}: row.{target_key}}}) "
                    f"MERGE (s)-[r:{kind}]->(t) SET r += row"
                )
                rows = records(tables[table])
                for start in range(0, len(rows), batch_size):
                    tx.run(query, rows=rows[start:start + batch_size]).consume()
            # Les volumes sont contrôlés dans la transaction ; toute discordance annule les données.
            counts = {}
            for table, (label, _) in NODE_SPECS.items():
                counts[table] = tx.run(f"MATCH (n:{label}) RETURN count(n) AS n").single()["n"]
            for table, (kind, *_) in EDGE_SPECS.items():
                counts[table] = tx.run(f"MATCH ()-[r:{kind}]->() RETURN count(r) AS n").single()["n"]
            errors = {name: (len(tables[name]), actual) for name, actual in counts.items() if len(tables[name]) != actual}
            if errors:
                raise ValueError(f"Volumes inattendus (attendu, observé) : {errors}. Utiliser une base dédiée au même échantillon.")
            return counts

        return session.execute_write(write)


def run(cfg):
    tables = build_graph_tables(cfg)
    # Ajout d'une propriété serveur, sans changer les colonnes publiques du contrat C1.
    # Elle évite de déduire l'équipe d'un tir depuis les clubs d'un joueur transféré.
    key = "course_file" if cfg["mode"] == "course" else "full_file"
    teams = pd.read_csv(cfg.file("processed", key), usecols=["shot_id", "team"])
    tables["shots"] = tables["shots"].merge(teams, on="shot_id", validate="one_to_one")
    with _driver(cfg) as driver:
        driver.verify_connectivity()
        return import_tables(driver, cfg, tables)


def main():
    parser = argparse.ArgumentParser(description="Importer le graphe PitchGraph dans Neo4j, sans doublons")
    parser.add_argument("--config")
    args = parser.parse_args()
    counts = run(load_config(args.config))
    for name, count in counts.items():
        print(f"{name}: {count} — volume vérifié")


if __name__ == "__main__":
    main()
