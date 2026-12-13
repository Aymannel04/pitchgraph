# Captures Neo4j Browser — Phase D

Les sept captures réalisées dans Neo4j Browser sont dans [reports/figures/graph](../reports/figures/graph/). Les étapes ci-dessous permettent de les reproduire.

Ouvrir <http://localhost:7474/browser/>, se connecter à `bolt://localhost:7687` avec les identifiants locaux. Ne pas inclure l'écran de connexion ni le mot de passe dans les captures.

Après `python -m pitchgraph.graph.import_neo4j` et `python -m pitchgraph.graph.queries --verify` :

1. Exécuter `CALL db.schema.visualization();`, choisir la vue Graph et enregistrer `reports/figures/graph/neo4j_schema.png`.
2. Définir les paramètres du Browser :

   ```cypher
   :param player => 'Mohamed Salah'
   :param limit => 10
   ```

3. Exécuter la requête ci-dessous, choisir la vue Graph et enregistrer `neo4j_player.png` dans le même dossier :

   ```cypher
   MATCH (p:Player {name: $player})-[r]-(n)
   RETURN p, r, n LIMIT $limit;
   ```

4. Depuis `src/pitchgraph/graph/queries.cypher`, copier et exécuter successivement les cinq requêtes `q1_top_shooters`, `q2_top_xg`, `q3_top_assisters`, `q4_team_xg_mean`, `q5_dangerous_zones`. Choisir la vue Table et enregistrer une capture par requête : `neo4j_q1.png` à `neo4j_q5.png`.
5. Vérifier que chaque image montre la requête, les colonnes et les résultats lisibles. Les interprétations sont dans le notebook 04 ; les chiffres décrivent les 60 matchs de l'échantillon, pas toute la saison.

La commande `queries --verify` compare les classements complets avec NetworkX. Le paramètre top 10 des captures sert seulement à la lisibilité.
