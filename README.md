# PitchGraph — Football Cognitive Analytics

Système intelligent d'analyse des performances tactiques et d'estimation de la qualité des occasions de but (xG), fondé sur le Machine Learning et un graphe de connaissances.

Projet du module **Cognitive Computing et Graphes de Connaissances** — ESI Rabat.
Équipe : Ayman, Nasr, Badr, Aya. Fiche de cadrage : [`docs/fiche_cadrage/fiche_cadrage.pdf`](docs/fiche_cadrage/fiche_cadrage.pdf).

**Contribuer :** lire [`AGENTS.md`](AGENTS.md) (contexte, règles, conventions de données) puis [`docs/PLAN_TRAVAIL.md`](docs/PLAN_TRAVAIL.md) (lots de travail restants, contrats, qui possède quels fichiers).

## État d'avancement

| Version | Contenu | État |
|---|---|---|
| V1 | Cahier des charges complet (phases A à E) | Phases A, B, C terminées ; D (graphe), E (application) et rapport en cours |
| V2 | xG entraîné sur les buts réels, calibration, nouveaux écrans | À venir |
| V3 | Graph Data Science : centralité, communautés, joueurs similaires | À venir |
| V4 | Copilote GraphRAG (question → Cypher) | À venir |
| V5 | Docker, CI, déploiement | À venir |

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
pip install -e .
```

## Pipeline de données (Phase A + features)

```bash
python -m pitchgraph.pipeline              # mode course : ~1 500 tirs (rendu du cours)
python -m pitchgraph.pipeline --mode full  # saison complète : 9 844 tirs
python -m pitchgraph.pipeline --force-download
```

Avec `make` : `make data`, `make data-full`, `make test`.

Étapes :

1. **Collecte** : télécharge `shots.csv`, `fixtures.csv`, `players.csv` (xGTables / Understat, EPL 2024/25) dans `data/raw`, avec URL, date et SHA-256 dans `download_log.json`.
2. **Nettoyage** : doublons, types, bornes, valeurs manquantes, séparation des buts contre son camp.
3. **Jointure** : tirs ↔ matchs (`fixture_id`), équipe du tireur via `side`, passeur rattaché à un `player_id`.
4. **Features** : distance, angle, zones du terrain, score au moment du tir, mi-temps, tranche de minutes.
5. **Échantillon** : matchs entiers tirés avec la graine 42 jusqu'à 1 500 tirs, 20 équipes garanties.

Sorties :

| Fichier | Contenu |
|---|---|
| `data/processed/football_shots.csv` | Échantillon du cours (livrable A) |
| `data/processed/football_shots_full.csv` | Saison complète (mode `full`) |
| `data/interim/shots_full_features.csv` | Tous les tirs avec features |
| `reports/data_quality.md` | Rapport qualité généré automatiquement |

Tous les paramètres (URL, graine, taille d'échantillon, dimensions du terrain, variables du modèle) sont dans `config/config.yaml`.


## Analyse exploratoire (Phase B)

```bash
python -m pitchgraph.analysis.eda   # ou : make eda
```

Écrit 11 figures dans `reports/figures/eda/` : les 5 visualisations imposées (carte des tirs, histogramme du xG, tirs par situation, xG moyen par partie du corps, matrice de corrélation) et les analyses temporelle, individuelle, collective, spatiale et situationnelle. Commentaires, vérification de l'angle et justification des variables : `notebooks/02_eda_features.ipynb`. Collecte et qualité pas à pas : `notebooks/01_collecte_qualite.ipynb`.

## Modélisation xG (Phase C)

```bash
python -m pitchgraph.models.train   # ou : make train
```

Régression de `understat_xg` : régression linéaire, forêt aléatoire, gradient boosting, chacun avec la cible brute (bornée à [0, 1]) et la cible logit. Séparation 80/20 par match, validation croisée `GroupKFold`, choix du meilleur modèle sur la validation croisée. Sorties : `models/best_xg_model.pkl` (pipeline complète), `models/metrics.csv`, `reports/figures/models/`. Détails et commentaires : `notebooks/03_modelisation.ipynb`.

## Notebooks

Les notebooks sont versionnés **exécutés, avec leurs sorties**. Pour les relancer : `make notebooks` (ou `jupyter nbconvert --to notebook --execute --inplace notebooks/<nom>.ipynb`).

## Features géométriques

Terrain de référence 105 m × 68 m, but attaqué en `x = 1`, centre en `y = 0,5`.

- `dist_x = 105 (1 − x)`, `dist_y = 68 (y − 0,5)`, `distance = √(dist_x² + dist_y²)`
- `angle = atan2(7,32 · dist_x, dist_x² + dist_y² − 3,66²)` : angle sous lequel le tireur voit les deux poteaux, dans [0, π]
- `zone` : `six_yard_box`, `central_box`, `wide_box`, `edge_of_box`, `long_range` (marquages réels) ; `zone_3` : `close`, `intermediate`, `far`

## Structure

```
config/        paramètres du projet
data/          raw, interim, processed (non versionnés)
docs/          fiche de cadrage (LaTeX + PDF), plan de travail
notebooks/     01_collecte_qualite … 04_graphe
src/pitchgraph data/, features/, models/, graph/, pipeline.py
app/           application Streamlit (Phase E)
models/        modèle sauvegardé (Phase C)
reports/       rapport qualité, figures
tests/         tests unitaires et anti-fuite
```

## Source des données

Statistiques [Understat](https://understat.com), distribuées par [xGTables](https://www.xgtables.io/understat-archive/premier-league/2024-25/) (distributeur indépendant, non officiel).

## Graphe NetworkX — lot D2

Le moteur `pitchgraph.graph.nx_backend` construit un `MultiDiGraph` depuis les tables du contrat C1 et exécute les cinq requêtes obligatoires et trois bonus du contrat C2. Les contrôles rejettent les clés dupliquées, relations orphelines et tirs sans contexte unique. Les exports interactifs pyvis et statiques sont dans `pitchgraph.graph.visualize`.

**État :** tables C1, NetworkX et Neo4j branchés sur les CSV réels de l'échantillon : **1 987 nœuds, 8 605 relations, 1 528 tirs, 60 matchs et 20 équipes**. Les 369 joueurs incluent les passeurs sans tir dans l'échantillon. L'import Neo4j et les huit requêtes Cypher sont implémentés ; la comparaison complète des réponses avec NetworkX est disponible. Les captures Neo4j Browser restent à réaliser.

Le notebook `notebooks/04_graphe.ipynb` contient le schéma, les contrôles de cohérence et les huit requêtes exécutées sur les **données réelles**, avec interprétations. Trois agrégats sont comparés directement au CSV pour vérifier les traversées du graphe. Les exports réels sont `reports/figures/graph/player_network.html` et `player_network.png`, autour de Mohamed Salah (joueur configurable).

```powershell
python -m pytest -q
python -m jupyter nbconvert --to notebook --execute --inplace notebooks/04_graphe.ipynb
```

Sélectionner l'environnement `.venv` et son noyau dans VS Code. Le notebook peut aussi être exécuté avec `--ExecutePreprocessor.kernel_name=pitchgraph` si ce noyau a été installé sous ce nom.

L'application peut déjà appeler le backend NetworkX :

```python
from pitchgraph.config import load_config
from pitchgraph.graph.service import run_query, player_network

cfg = load_config()
ranking = run_query("q2_top_xg", cfg, backend="networkx")
nodes, edges = player_network(cfg, cfg["graph"]["example_player"], backend="networkx")
```

Le service lit les identifiants Neo4j dans `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, puis dans `.streamlit/secrets.toml` si les variables ne sont pas définies. Le mode `auto` signale le repli vers NetworkX si Neo4j n'est pas joignable ; le mode `neo4j` explicite remonte l'erreur. Le service enrichit les tirs NetworkX avec `team` depuis le CSV nettoyé pour éviter les ambiguïtés des joueurs transférés (le contrat C1 ne conserve pas le côté du tir).

Le test de parité Neo4j est optionnel, ignoré par défaut. Après import D1 dans une base de test dédiée contenant le même échantillon, définir `PITCHGRAPH_TEST_NEO4J=1` et les identifiants, puis lancer `python -m pytest tests/test_graph_service.py -q`. Le départage des ex aequo dans les requêtes Cypher doit suivre le tri déterministe documenté dans `nx_backend.sort_result`.

## Neo4j — import et requêtes (lot D1)

1. Démarrer la base locale : `docker start pitchgraph-neo4j` (si ce conteneur a déjà été créé).
2. Renseigner les variables d'environnement ou copier `.streamlit/secrets.toml.example` vers `.streamlit/secrets.toml` **si ce fichier n'existe pas encore**, puis saisir les vrais identifiants dans ce fichier local ignoré par Git.
3. Depuis l'environnement Python du projet :

```powershell
python -m pitchgraph.graph.import_neo4j
python -m pitchgraph.graph.import_neo4j       # mêmes volumes : aucun doublon
python -m pitchgraph.graph.queries --backend neo4j
python -m pitchgraph.graph.queries --verify  # toutes les réponses, pas seulement le top 10
```

L'import installe six contraintes d'unicité, crée les nœuds avant les relations, utilise `MERGE` et des lots `UNWIND`. Les données et leurs contrôles de volumes sont dans une transaction unique : une erreur annule les écritures de données. Les contraintes sont installées séparément. Le script ne supprime rien : utiliser une base dédiée au même échantillon. Des données anciennes sous les mêmes labels provoquent une erreur de volumes, plutôt qu'une suppression automatique.

Les tables publiques C1 sont inchangées. L'import ajoute la propriété serveur `Shot.team`, issue du CSV nettoyé, pour traiter correctement les transferts. Les requêtes sont définies une seule fois dans `src/pitchgraph/graph/queries.cypher` et exposées par `cypher.CYPHER`. Elles sont exécutées en lecture par le service. La comparaison produit `reports/neo4j_validation.json` sans identifiants de connexion.

Le notebook 04 vérifie deux imports successifs, les huit requêtes complètes et le sous-graphe du joueur si Neo4j est joignable ; sinon il signale explicitement que cette validation n'a pas été exécutée. Les tests unitaires n'ont pas besoin de serveur. Pour activer aussi le test réel :

```powershell
$env:PITCHGRAPH_TEST_NEO4J = "1"
python -m pytest -q
```

Captures Browser à réaliser : suivre `docs/NEO4J_CAPTURES.md`. Les PNG NetworkX ne remplacent pas ces captures.
