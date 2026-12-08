# Plan de travail — reste de la V1

Ce document découpe tout le travail restant de la V1 en **6 lots indépendants**, pour que plusieurs personnes (et leurs agents de code) avancent **en même temps sans se marcher dessus**. Lire d'abord [`AGENTS.md`](../AGENTS.md) (contexte, règles, conventions de données).

Principe : chaque lot **possède ses fichiers** (personne d'autre ne les modifie) et respecte des **contrats** (noms de fonctions, colonnes, labels) fixés ici. Grâce aux contrats, un lot peut commencer avant que celui dont il dépend soit fini : il code contre l'interface, avec de petites données factices si besoin.

---

## 1. Vue d'ensemble

| Lot | Contenu | Responsable suggéré | Dépend de | Peut commencer |
|---|---|---|---|---|
| **D1** | Tables du graphe + import Neo4j + requêtes Cypher + captures | Badr | — | tout de suite |
| **D2** | Graphe NetworkX (repli) + service de requêtes + visualisation + notebook 04 | Nasr | contrat C1 (D1 livre `tables.py` en premier) | tout de suite (contre le contrat) |
| **E1** | App Streamlit : socle + Dashboard + Shot Analysis | Aya | — | tout de suite |
| **E2** | App : xG Prediction (+ carte de chaleur du modèle) + Knowledge Graph | Ayman | C3 (E1), C2 (D2) | tout de suite (prédiction), page graphe contre le contrat |
| **R** | Rapport final (11 points) | Aya (coordination), chacun écrit sa partie | résultats D et E pour les sections 8 à 10 | tout de suite (sections 1 à 7) |
| **I** | Intégration, revue, README final, gel de la V1 | Ayman | tout | en continu, final à la fin |

Les responsables sont une **suggestion** : celui qui prend un lot le note dans le tableau de suivi (section 7) et crée sa branche.

```
          C1 (tables)                 C2 (requêtes)
   D1 ───────────────► D2 ─────────────────────────► E2 (page Knowledge Graph)
   │                                                  ▲
   └── captures Neo4j ──────────────► R (section 8-9) │
                                                      │
   E1 ── C3 (socle app : app/common.py) ──────────────┘
   E2 ── C4 (prédiction : models/predict.py)
   I  ── revue de chaque PR, intégration, gel
```

### Jalons

| Jalon | Contenu | Repère |
|---|---|---|
| J1 | Contrats livrés : `graph/tables.py` (D1) et `app/common.py` (E1) fusionnés dans `main` | fin du jour 1 |
| J2 | Graphe interrogeable (Neo4j ET NetworkX), 4 pages de l'app fonctionnelles | jour 4–5 |
| J3 | Intégration : app branchée sur le graphe, captures faites, `make all` depuis un clone propre | jour 6 |
| J4 | Rapport complet, README final, **gel du code** (tag `v1.0`) | jour 8 |
| J5 | Revue croisée et répétition de la soutenance : chacun sait présenter une partie qui n'est pas la sienne | avant la soutenance |

---

## 2. Contrats (interfaces partagées) — à respecter à la lettre

Toute modification d'un contrat doit être annoncée à l'équipe et signalée dans la PR.

### C1 — Tables du graphe (`src/pitchgraph/graph/tables.py`, propriétaire D1)

```python
def build_graph_tables(cfg: Config) -> dict[str, pd.DataFrame]: ...
```

Construit à partir de `data/processed/football_shots.csv` (échantillon) + `data/raw/fixtures.csv` et `data/raw/players.csv` (nettoyés avec `pitchgraph.data.clean`). Aucune base de données : uniquement des DataFrames. Clés renvoyées et colonnes **exactes** :

**Nœuds**

| Clé | Label Neo4j | Colonnes (la 1re est la clé unique) |
|---|---|---|
| `players` | `Player` | `player_id` (int), `name`, `position` (`Unknown` si absent) |
| `teams` | `Team` | `team_id` (identifiant texte dérivé du nom, ex. `manchester-united`), `name` |
| `matches` | `Match` | `fixture_id`, `date`, `home`, `away`, `home_goals`, `away_goals`, `score` (ex. `2-1`), `home_xg`, `away_xg` |
| `shots` | `Shot` | `shot_id`, `minute`, `half`, `x`, `y`, `distance`, `angle_deg`, `understat_xg`, `result`, `is_goal`, `shot_type`, `last_action`, `game_state` |
| `situations` | `Situation` | `name` |
| `zones` | `Zone` | `name`, `zone_3` |

**Relations** (une ligne = une relation)

| Clé | Type Neo4j | Colonnes |
|---|---|---|
| `plays_for` | `(Player)-[:PLAYS_FOR]->(Team)` | `player_id`, `team_id`, `n_shots`, `n_assists` |
| `participates_in` | `(Team)-[:PARTICIPATES_IN]->(Match)` | `team_id`, `fixture_id`, `side` (`h`/`a`), `goals` |
| `takes_shot` | `(Player)-[:TAKES_SHOT]->(Shot)` | `player_id`, `shot_id` |
| `assists` | `(Player)-[:ASSISTS]->(Shot)` | `player_id`, `shot_id` (uniquement si le passeur est connu) |
| `occurs_in` | `(Shot)-[:OCCURS_IN]->(Match)` | `shot_id`, `fixture_id` |
| `has_situation` | `(Shot)-[:HAS_SITUATION]->(Situation)` | `shot_id`, `situation` |
| `located_in` | `(Shot)-[:LOCATED_IN]->(Zone)` | `shot_id`, `zone` |
| `assisted_to` | `(Player)-[:ASSISTED_TO]->(Player)` | `assister_id`, `shooter_id`, `n`, `xg` (relation **dérivée**, pour l'analyse des duos) |

Règles de construction (exigences du cahier des charges) :
- `Player` = tous les tireurs **et** tous les passeurs de l'échantillon (un passeur peut n'avoir jamais tiré).
- `PLAYS_FOR` vient des tirs et passes de l'échantillon (l'équipe d'un tir est `team`). Un joueur transféré peut avoir 2 relations `PLAYS_FOR`.
- `ASSISTS` n'est créée **que** si `assister_id` est connu. Pas de relation non justifiée par les données : le graphe représente les **contributions aux occasions**, pas un réseau complet de passes (Understat ne fournit que la dernière passe).
- Les buts contre son camp ne sont pas des `Shot`.

### C2 — Requêtes cognitives (`src/pitchgraph/graph/service.py`, propriétaire D2 ; textes Cypher : D1)

```python
QUERY_NAMES = ["q1_top_shooters", "q2_top_xg", "q3_top_assisters", "q4_team_xg_mean", "q5_dangerous_zones",
               "b1_duos", "b2_over_under", "b3_team_situation"]

def available_backend(cfg) -> str: ...                     # "neo4j" si joignable, sinon "networkx"
def run_query(name: str, cfg, backend: str | None = None, limit: int | None = None) -> pd.DataFrame: ...
def player_network(cfg, player_name: str, backend: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]: ...
    # (nœuds : id, label, type ; arêtes : source, target, type) autour d'un joueur, pour la visualisation
```

Les deux backends (Neo4j et NetworkX) renvoient **les mêmes colonnes, dans le même ordre, triées pareil** :

| Nom | Question du cahier des charges | Colonnes | Tri |
|---|---|---|---|
| `q1_top_shooters` | Joueurs avec le plus de tirs | `player`, `team`, `shots` | `shots` ↓ |
| `q2_top_xg` | Joueurs au xG cumulé le plus élevé | `player`, `team`, `xg_total`, `shots`, `goals` | `xg_total` ↓ |
| `q3_top_assisters` | Joueurs les plus impliqués dans les passes décisives associées aux tirs | `player`, `team`, `assists`, `xg_assisted` | `assists` ↓ puis `xg_assisted` ↓ |
| `q4_team_xg_mean` | Équipes aux occasions de xG moyen le plus élevé | `team`, `shots`, `xg_mean`, `matches` | `xg_mean` ↓ |
| `q5_dangerous_zones` | Zones concentrant les occasions les plus dangereuses | `zone`, `zone_3`, `shots`, `xg_mean`, `xg_total`, `goals` | `xg_mean` ↓ |
| `b1_duos` (bonus) | Duos passeur → tireur | `assister`, `shooter`, `shots`, `xg` | `xg` ↓ |
| `b2_over_under` (bonus) | Sur/sous-performance buts − xG | `player`, `team`, `goals`, `xg_total`, `goals_minus_xg` | `goals_minus_xg` ↓ |
| `b3_team_situation` (bonus) | Profil d'équipe par situation | `team`, `situation`, `shots`, `xg_mean` | `team` ↑ puis `shots` ↓ |

`team` d'un joueur transféré = noms des équipes séparés par `, `. `limit` par défaut : `cfg["graph"]["top_n"]` (non appliqué à `q5` et `b3`). Les arrondis se font à l'affichage, pas dans la requête.

### C3 — Socle de l'application (`app/common.py`, propriétaire E1)

```python
def get_cfg() -> Config: ...                     # load_config(), mis en cache
def load_shots() -> pd.DataFrame: ...            # @st.cache_data ; message clair + st.stop() si le fichier manque
def load_model(): ...                            # @st.cache_resource ; message clair si le .pkl manque
def page_header(title: str, subtitle: str) -> None: ...
```

Message si des fichiers manquent : indiquer la commande à lancer (`python -m pitchgraph.pipeline` ou `python -m pitchgraph.models.train`).
Point d'entrée : `streamlit run app/Accueil.py` ; pages dans `app/pages/` (`1_Dashboard.py`, `2_Shot_Analysis.py`, `3_xG_Prediction.py`, `4_Knowledge_Graph.py`).

### C4 — Prédiction (`src/pitchgraph/models/predict.py`, propriétaire E2)

```python
def build_shot_row(cfg, x: float, y: float, minute: int, situation: str, shot_type: str,
                   last_action: str = "Unknown", score_diff: int = 0, is_home: int = 1) -> pd.DataFrame: ...
def predict_xg(model, row: pd.DataFrame) -> float: ...
def interpret_xg(value: float, cfg) -> str: ...          # seuils dans config.yaml (app.xg_levels)
def xg_grid(model, cfg, situation: str, shot_type: str, last_action: str = "Unknown") -> pd.DataFrame: ...
```

`build_shot_row` renvoie **une ligne avec exactement les colonnes d'entrée du modèle** (`model.numeric_features` + `model.categorical_features`, dans cet ordre). Distance, angle et zone calculés **avec `pitchgraph.features.geometry`** ; `half` = 1 si minute ≤ 45 sinon 2 ; `game_state` déduit de `score_diff`. Aucun ré-encodage à la main : la pipeline sauvegardée s'en charge.

---

## 3. Fichiers : qui possède quoi

| Fichier / dossier | Lot propriétaire |
|---|---|
| `src/pitchgraph/graph/tables.py`, `import_neo4j.py`, `queries.cypher`, `cypher.py` | D1 |
| `reports/figures/graph/` (captures Neo4j Browser) | D1 |
| `.streamlit/secrets.toml.example` | D1 |
| `src/pitchgraph/graph/nx_backend.py`, `service.py`, `visualize.py` | D2 |
| `notebooks/04_graphe.ipynb` | D2 (section Neo4j et interprétations Cypher fournies par D1) |
| `tests/test_graph_tables.py` | D1 |
| `tests/test_graph_service.py` | D2 |
| `app/Accueil.py`, `app/common.py`, `app/pages/1_Dashboard.py`, `app/pages/2_Shot_Analysis.py` | E1 |
| `src/pitchgraph/models/predict.py`, `tests/test_predict.py` | E2 |
| `app/pages/3_xG_Prediction.py`, `app/pages/4_Knowledge_Graph.py` | E2 |
| `reports/figures/app/` (captures de l'app) | E1 (pages 1–2) et E2 (pages 3–4) |
| `reports/rapport/` (sources du rapport), `reports/rapport.pdf` | R |
| `README.md`, `Makefile`, `requirements.txt`, `config/config.yaml` | **partagés** : chacun ajoute sa section, I fait la synthèse finale |
| `src/pitchgraph/data/`, `features/`, `analysis/`, `models/{estimators,train,evaluate}.py`, notebooks 01–03 | **gelés** (phases A–C) : ne pas modifier sans accord de l'équipe |

Les sections `graph:` et `app:` de `config/config.yaml` existent déjà (valeurs par défaut) : les compléter plutôt que d'en créer d'autres.

---

## 4. Détail des lots

### D1 — Tables du graphe, Neo4j, Cypher (Badr)

Exigences du cahier des charges (D.5, D.6) : définir le schéma, entités, propriétés, relations ; construire le graphe depuis les données nettoyées ; importer dans Neo4j ; vérifier la cohérence ; exécuter les requêtes Cypher ; visualiser ; captures d'écran.

1. **En premier (jalon J1)** : `graph/tables.py` selon C1 + `tests/test_graph_tables.py` (clés uniques, aucune relation orpheline, `ASSISTS` seulement si passeur connu, nombre de `TAKES_SHOT` = nombre de tirs). PR dédiée, fusionnée vite : D2 en dépend.
2. Neo4j Community via Docker (un seul conteneur) :
   ```powershell
   docker run -d --name pitchgraph-neo4j -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/<mot_de_passe> neo4j:5-community
   ```
   Identifiants dans `.streamlit/secrets.toml` ou variables d'environnement ; fournir `.streamlit/secrets.toml.example` (sans vrai mot de passe).
3. `graph/import_neo4j.py` (`python -m pitchgraph.graph.import_neo4j`) : **idempotent** (relancer ne duplique rien) — contraintes d'unicité, `MERGE`, `UNWIND` par lots (`graph.batch_size`), nœuds avant relations, puis **contrôle des volumes** (nombre de nœuds et relations par type comparé aux tables, affiché).
4. `graph/queries.cypher` (les 8 requêtes lisibles, commentées) + `graph/cypher.py` (`CYPHER: dict[str, str]`, mêmes noms que C2, paramètre `$limit`). Résultats conformes aux colonnes de C2.
5. Captures Neo4j Browser dans `reports/figures/graph/` : schéma (`CALL db.schema.visualization()`), sous-graphe d'un joueur (ex. Salah), chacune des 5 requêtes obligatoires.
6. Texte d'interprétation de chaque requête (pour le notebook 04 et le rapport, sections 8–9).

**Terminé quand** : import relançable sans doublon, volumes vérifiés, 5 + 3 requêtes exécutables, captures présentes, tests verts **sans** serveur Neo4j.

### D2 — NetworkX, service de requêtes, visualisation, notebook 04 (Nasr)

Le cahier des charges autorise NetworkX si Neo4j ne peut pas être installé ; on fournit **les deux** pour que l'app fonctionne partout.

1. `graph/nx_backend.py` : `build_nx_graph(tables) -> nx.MultiDiGraph` (mêmes labels et types que Neo4j, attribut `label` sur les nœuds, `type` sur les arêtes) + les 8 requêtes calculées sur le graphe (ou sur les tables), colonnes de C2.
2. `graph/service.py` selon C2 : choix automatique du backend (`graph.backend` = `auto` | `neo4j` | `networkx`), `run_query`, `player_network`. Si Neo4j n'est pas joignable, bascule silencieuse sur NetworkX avec un message.
3. `graph/visualize.py` : visualisation interactive pyvis (HTML) d'un sous-graphe (joueur, équipe) + une figure statique Matplotlib/NetworkX pour le rapport, dans `reports/figures/graph/`. Limiter la taille (`graph.viz_max_nodes`).
4. `tests/test_graph_service.py` : sur des tables factices, chaque requête renvoie les bonnes colonnes et les bons chiffres (calculés à la main) ; si un Neo4j est disponible, test optionnel (ignoré sinon) qui vérifie que les deux backends donnent le même résultat.
5. `notebooks/04_graphe.ipynb` (livrable D) : schéma, entités et relations justifiées, construction, contrôles de cohérence, les 5 requêtes + 3 bonus avec interprétation, visualisations, limites (graphe de contributions, pas de réseau de passes complet). Exécuté avec ses sorties.

**Terminé quand** : `run_query` renvoie les 8 résultats avec le backend NetworkX, notebook 04 exécuté, tests verts.

### E1 — Socle de l'app, Dashboard, Shot Analysis (Aya)

1. **En premier (jalon J1)** : `app/common.py` selon C3 + `app/Accueil.py` (présentation du projet, navigation, rappel « le modèle reproduit le xG d'Understat »). PR rapide : E2 en dépend.
2. `pages/1_Dashboard.py` (module 1 du cahier des charges) : nombre total de tirs, de joueurs, de matchs, xG moyen, xG cumulé (indicateurs en haut), **classement des joueurs par xG cumulé**. Bonus : quelques graphiques Plotly (xG par équipe par match, par situation).
3. `pages/2_Shot_Analysis.py` (module 2) : **carte des tirs sur un terrain** (réutiliser `pitchgraph.analysis.pitch` / `eda.shot_map_figure`, ou une version Plotly avec le même repère), **filtre par joueur**, **filtre par équipe**, analyse des situations de jeu, comparaison des zones de tir. Les tableaux viennent de `pitchgraph.analysis.eda` (`summarize`, `spatial_tables`, `situational_tables`) : ne pas réécrire les calculs.
4. Captures des pages 1–2 dans `reports/figures/app/`.

**Terminé quand** : les deux pages fonctionnent avec tous les filtres, aucune logique de calcul dupliquée, captures présentes.

### E2 — xG Prediction et Knowledge Graph (Ayman)

1. `models/predict.py` selon C4 + `tests/test_predict.py` (colonnes identiques à l'entraînement, xG dans [0, 1], penalty > tir de 30 m, ligne construite = ligne du fichier pour un tir réel).
2. `pages/3_xG_Prediction.py` (module 3) : saisie de x, y (curseurs ou clic sur le terrain), minute, situation, partie du corps, action précédente ; afficher le **xG estimé**, son **interprétation**, les **caractéristiques du tir saisi** (distance, angle, zone calculés) et la **carte de chaleur du xG du modèle** sur le terrain. Rappel visible : modèle entraîné pour reproduire le xG d'Understat.
3. `pages/4_Knowledge_Graph.py` (module 4) : exploration des joueurs et des équipes, visualisation des relations joueur–tirs (pyvis via `graph.visualize`), relations de contribution (`ASSISTS`, duos), **exécution des requêtes cognitives** (liste déroulante des 8 requêtes de C2, tableau + graphique). Avant la fin de D2, coder contre C2 avec un petit jeu factice.
4. Captures des pages 3–4.

**Terminé quand** : prédiction identique à `model.predict` sur des tirs réels, 8 requêtes affichées, fonctionne avec ET sans Neo4j.

### R — Rapport final (Aya coordonne ; chacun écrit sa partie)

Structure **imposée** par le cahier des charges (11 points) :

| # | Section | Auteur suggéré | Sources |
|---|---|---|---|
| 1 | Contexte et problématique | Aya | fiche de cadrage |
| 2 | Présentation de la dataset | Nasr | notebook 01, `reports/data_quality.md` |
| 3 | Opérations de préparation | Nasr | notebook 01 (nettoyage, jointure, échantillon, correction du temps additionnel) |
| 4 | Analyse exploratoire et interprétation | Aya | notebook 02, `reports/figures/eda/` |
| 5 | Caractéristiques créées | Nasr | notebook 02, section 7 |
| 6 | Algorithmes utilisés | Ayman | notebook 03 |
| 7 | Comparaison des modèles et discussion (dont **xG ≠ but réel** et limites des métriques) | Ayman | notebook 03, `models/metrics.csv` |
| 8 | Graphe de connaissances | Badr | notebook 04, captures |
| 9 | Requêtes cognitives | Badr | notebook 04, captures |
| 10 | Application | Aya | captures `reports/figures/app/` |
| 11 | Limites et perspectives (V2 à V5) | Ayman | fiche de cadrage, section 6 |

Format au choix de l'équipe (LaTeX comme la fiche de cadrage, ou Word), sources dans `reports/rapport/`, PDF final `reports/rapport.pdf`. Les sections 1 à 7 peuvent être rédigées **dès maintenant**.

### I — Intégration et gel (Ayman)

- Relire chaque PR (respect des contrats, règles d'`AGENTS.md`).
- `README.md` final : installation, toutes les commandes, lancement de Neo4j et de l'app, captures, état d'avancement.
- Test de bout en bout depuis un **clone propre** : installation → pipeline → train → eda → import Neo4j → app → tests.
- Vérification finale avec la checklist de la section 6, puis tag `v1.0` (gel du code).

---

## 5. Règles de travail en parallèle

- Une branche par lot (`feat/d1-neo4j`, `feat/d2-networkx`, `feat/e1-app-dashboard`, `feat/e2-prediction-graph`, `docs/rapport`). PR relue par un autre membre.
- Les contrats C1 (D1) et C3 (E1) sont fusionnés **en premier** ; les autres lots se rebasent dessus (`git pull --rebase origin main`).
- On ne modifie pas les fichiers d'un autre lot. Besoin d'un changement ? On le demande à son propriétaire (ou on ouvre une petite PR qu'il relit).
- Fichiers partagés (`config.yaml`, `requirements.txt`, `README.md`, `Makefile`) : ajouter uniquement sa section, en fin de bloc concerné.
- Tests sans dépendance externe : la suite `pytest` doit passer sur une machine **sans Neo4j**.
- Notebooks : ré-exécuter avant de committer (sorties versionnées).

## 6. Checklist de conformité V1 (cahier des charges)

Phase D
- [ ] Schéma du graphe (6 entités, 7 relations imposées + `ASSISTED_TO` dérivée), propriétés documentées
- [ ] Scripts d'importation (idempotents) + contrôle de cohérence des relations
- [ ] Graphe Neo4j opérationnel **et** représentation NetworkX
- [ ] 5 requêtes Cypher obligatoires exécutables + interprétées (+ 3 bonus)
- [ ] Visualisation du graphe + captures d'écran

Phase E
- [ ] Dashboard : tirs, joueurs, matchs, xG moyen, xG cumulé, classement des joueurs par xG cumulé
- [ ] Shot Analysis : terrain, filtre joueur, filtre équipe, situations, comparaison des zones
- [ ] xG Prediction : x, y, minute, situation, partie du corps, action précédente → xG, interprétation, caractéristiques ; **modèle de la Phase C, même prétraitement**
- [ ] Knowledge Graph : joueurs, équipes, relations joueurs–tirs, contributions aux occasions, requêtes de la Phase D
- [ ] Application légère, exécutable en local ; captures ; instructions d'exécution

Final
- [ ] Rapport en 11 points (avec la distinction xG Understat / but réel)
- [ ] README : installation et exécution complètes
- [ ] Tout se relance depuis un clone propre ; tests verts

## 7. Suivi

| Lot | Pris par | Branche | État | PR |
|---|---|---|---|---|
| D1 | Avec Codex | feat/d1-neo4j | Tables, import Neo4j et huit requêtes réalisés ; captures Browser à faire | |
| D2 | Nasr (avec Codex) | feat/d1-neo4j | NetworkX réel et parité des huit requêtes vérifiés ; notebook 04 mis à jour | |
| E1 | Avec Codex | feat/e1-e2-streamlit | Socle, Dashboard et Shot Analysis implémentés et testés ; captures et revue visuelle à faire | |
| E2 | Avec Codex | feat/e1-e2-streamlit | Prédiction, carte xG et page graphe implémentées et testées ; captures et revue visuelle à faire | |
| R | | | à faire | |
| I | | | en continu | |
