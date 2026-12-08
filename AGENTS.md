# AGENTS.md — PitchGraph

Ce fichier donne à un agent de code (Codex ou autre) et à tout nouveau contributeur le contexte complet du projet : quoi, où, comment, et les règles à ne jamais enfreindre. **Le lire en entier avant toute modification.**
La répartition du travail restant (qui fait quoi, quels fichiers, quelles interfaces) est dans [`docs/PLAN_TRAVAIL.md`](docs/PLAN_TRAVAIL.md).

---

## 1. Le projet en bref

**PitchGraph — Football Cognitive Analytics.** Projet du module *Cognitive Computing et Graphes de Connaissances* (ESI Rabat, équipe : Ayman, Nasr, Badr, Aya). Le cahier des charges de l'enseignant est imposé : la **V1 doit le satisfaire à la lettre** (phases A à E + rapport + README).

À partir des tirs de la Premier League 2024/25 (données Understat distribuées par xGTables) :
1. analyser et visualiser les performances (individuelles, collectives, spatiales, situationnelles) ;
2. **estimer le xG** d'un tir par régression supervisée, la cible étant `understat_xg` ;
3. représenter les connaissances dans un **graphe Neo4j** (joueurs, équipes, matchs, tirs, situations, zones) interrogé en Cypher ;
4. exposer le tout dans une **application Streamlit** à 4 espaces.

> ⚠️ Distinction obligatoire (cahier des charges) : le modèle apprend à **reproduire le xG d'Understat**. Il ne prédit pas si le tir finit en but. Ne jamais écrire le contraire dans le code, l'app ou le rapport.

Documents de référence :
- `docs/fiche_cadrage/fiche_cadrage.pdf` (source `.tex`) : plan complet, schéma du graphe, architecture, versions V1 à V5.
- Cahier des charges de l'enseignant : PDF fourni à l'équipe (hors dépôt). Les exigences des phases restantes sont recopiées dans `docs/PLAN_TRAVAIL.md`.

## 2. État d'avancement

| Phase | Contenu | État |
|---|---|---|
| A | Collecte, nettoyage, jointure, échantillon, rapport qualité | ✅ terminé (`notebooks/01_collecte_qualite.ipynb`) |
| B | EDA, 5 visualisations imposées, features distance / angle / zones | ✅ terminé (`notebooks/02_eda_features.ipynb`) |
| C | 3 modèles de régression, comparaison, `best_xg_model.pkl` | ✅ terminé (`notebooks/03_modelisation.ipynb`) |
| D | Graphe de connaissances Neo4j + repli NetworkX, requêtes Cypher | ⏳ à faire |
| E | Application Streamlit (4 espaces) | ⏳ à faire |
| Final | Rapport (11 points), README final, captures | ⏳ à faire |

**Ne pas commencer de travail V2+ (xG sur buts réels, GDS, GraphRAG, Docker/CI) avant que la V1 soit terminée et gelée.**

## 3. Installation (à faire une fois après le clone)

Python 3.11 ou plus, requis par Streamlit 1.68 (l'équipe utilise 3.12). Sous Windows PowerShell :

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
python -m ipykernel install --user --name pitchgraph --display-name "Python (pitchgraph)"
```

Les **données et le modèle ne sont pas dans Git**. Il faut les régénérer (environ 1 minute) :

```powershell
python -m pitchgraph.pipeline          # télécharge et prépare data/ (mode course, 1 528 tirs)
python -m pitchgraph.models.train      # entraîne et écrit models/best_xg_model.pkl
python -m pitchgraph.analysis.eda      # (optionnel) régénère les figures de l'EDA
python -m pytest -q                    # doit afficher : tous les tests passent
```

`make` n'est pas installé par défaut sous Windows : utiliser les commandes `python -m …` ci-dessus (le `Makefile` liste les mêmes commandes ; `mingw32-make` fonctionne s'il est installé).

## 4. Architecture du dépôt

```
config/config.yaml            TOUS les paramètres (chemins, graine, URL, terrain, modèle, EDA)
src/pitchgraph/
  config.py                   load_config() -> Config ; cfg.path("processed"), cfg.file("models", "best_model")
  pipeline.py                 Phase A : collecte -> nettoyage -> jointure -> features -> échantillon -> rapport
  data/                       download, clean, join, sample, quality
  features/                   geometry (distance, angle, zones), context (score au moment du tir, mi-temps), build
  analysis/                   eda (tableaux + figures de la Phase B), pitch (dessin du demi-terrain)
  models/                     estimators (pipeline sklearn), train (split, CV, sélection, sauvegarde), evaluate (figures)
  graph/                      Phase D (vide pour l'instant)
app/                          Phase E (vide pour l'instant)
notebooks/                    01_collecte_qualite, 02_eda_features, 03_modelisation (04_graphe à créer)
tests/                        tests unitaires et anti-fuite (pytest)
reports/                      data_quality.md, figures/eda, figures/models (figures/graph et rapport à venir)
models/                       metrics.csv, cv_metrics.csv, permutation_importance.csv, model_summary.json (+ .pkl non versionné)
data/                         raw / interim / processed (non versionnés)
```

Principe : **la logique vit dans `src/pitchgraph/`, testée** ; les notebooks et l'app ne font qu'appeler ces fonctions et commenter. Ne pas dupliquer de logique dans un notebook ou dans l'app.

## 5. Données : conventions à connaître absolument

Fichier principal : `data/processed/football_shots.csv` (1 528 tirs, 60 matchs entiers, 20/20 équipes, 36 colonnes). Dictionnaire complet des colonnes : dernière section du notebook 01.

- **Source** : `shots.csv` (9 878 tirs), `fixtures.csv` (380 matchs), `players.csv` (562 joueurs) dans `data/raw/`.
- **Échantillon** : matchs **entiers** tirés au hasard (graine 42) jusqu'à ~1 500 tirs, toutes les équipes présentes. Chaque équipe y a 3 à 10 matchs → comparer les équipes **par match**, pas en totaux.
- **Coordonnées** : `x`, `y` normalisés dans [0, 1], but attaqué en `x = 1`, axe du but en `y = 0,5`. En mètres (terrain 105 × 68) : `dist_x = 105(1 − x)`, `dist_y = 68(y − 0,5)`. Pour calculer distance, angle et zone, **toujours** utiliser `pitchgraph.features.geometry` (`distance`, `angle`, `zone`), jamais une formule recopiée.
- **Zones** : `zone` ∈ {`six_yard_box`, `central_box`, `wide_box`, `edge_of_box`, `long_range`} (marquages réels) ; `zone_3` ∈ {`close`, `intermediate`, `far`}.
- **Équipes** : il n'y a **pas d'identifiant d'équipe**, seulement des noms. L'équipe du tireur est déduite de `side` (`h` = domicile, `a` = extérieur). 12 joueurs ont changé de club en cours de saison (`club` = « Club A,Club B » dans `players.csv`) : l'équipe d'un tir est celle de `team`, match par match.
- **Passeurs** : `assisted_by` est un **nom** ; il est rattaché à `assister_id` (100 % résolus). 25 % des tirs n'ont pas de passeur : c'est une information, pas une erreur.
- **Buts contre son camp** (34 `OwnGoal`) : retirés des tirs (ce ne sont pas des tirs), gardés dans `data/interim/own_goals.csv` pour reconstituer les scores. Convention : `side` = équipe du joueur qui marque contre son camp, le but compte pour l'adversaire.
- **Ordre chronologique = ordre des `shot_id`, pas des minutes.** Understat note le temps additionnel de 1re mi-temps 46, 47… (45+1…). `half` est déduit en tenant compte de cela (`features/context.py`). Ne jamais trier les événements d'un match par minute.
- `last_action` manquant → catégorie `Unknown`.

## 6. Le modèle (Phase C, terminé)

- Cible `understat_xg`. Entrées (dans `config.yaml`, `model.numeric_features` et `model.categorical_features`) : `x, y, distance, angle, minute, score_diff` + `situation, shot_type, last_action, zone, game_state, is_home, half`.
- **Variables interdites** (`model.forbidden`) : cible, `result`, `is_goal`, tous les identifiants, noms de joueurs. Un test le vérifie.
- `models/best_xg_model.pkl` = **pipeline scikit-learn complète** (prétraitement + régresseur, sorties bornées dans [0, 1]). Pour prédire : construire un `DataFrame` avec **exactement** les colonnes d'entrée ci-dessus, puis `joblib.load(...).predict(df)`. Ne jamais ré-encoder à la main.
- Modèle retenu : régression linéaire sur cible logit (CV RMSE 0,082, test R² 0,64). Choisi sur la validation croisée, **jamais sur le test**.
- Séparation entraînement/test **par match** (`GroupShuffleSplit` sur `fixture_id`).

## 7. Règles (non négociables)

1. **Paramètres** : tout chemin, graine, URL, seuil ou nom de fichier va dans `config/config.yaml`. Rien en dur dans le code.
2. **Graine 42** partout (`cfg["seed"]`).
3. **Secrets** : identifiants Neo4j dans `.streamlit/secrets.toml` ou des variables d'environnement (`NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`). Jamais dans le code, `config.yaml` ou Git.
4. **Git** : ni données (`data/`), ni modèles `.pkl`, ni secrets. Vérifier `git status` avant chaque commit.
5. **Tests** : `python -m pytest -q` doit passer avant chaque commit. Toute nouvelle logique a ses tests dans `tests/` (données synthétiques, pas de dépendance à Neo4j : les tests doivent passer sans serveur).
6. **Style** : noms clairs ; **commentaires en français** sur les parties importantes (formules, conventions de données, choix anti-fuite, logique non évidente). `ruff check src tests` propre (longueur de ligne 140).
7. **Notebooks** : versionnés **exécutés, avec leurs sorties**. Les relancer avant de committer : `jupyter nbconvert --to notebook --execute --inplace notebooks/<nom>.ipynb`. Noyau : `Python (pitchgraph)`.
8. **Ne pas modifier** le comportement des phases A à C (pipeline, features, modèle) sans en parler à l'équipe : l'app, le graphe et le rapport en dépendent. Une correction de bug est bienvenue, mais dans une PR séparée, expliquée.
9. **Rester dans son lot** : chaque lot de `docs/PLAN_TRAVAIL.md` possède ses fichiers. Les fichiers partagés (`config.yaml`, `requirements.txt`, `README.md`, `Makefile`) se modifient **en ajoutant sa propre section**, sans réécrire celles des autres.
10. **Langue** : documents, commentaires, notebooks, app et rapport en français. Messages de commit en anglais au format conventionnel.

## 8. Flux de travail Git

- Ne jamais pousser directement sur `main`. Une branche par lot : `feat/d1-neo4j`, `feat/e1-dashboard`, etc.
- Commits petits et clairs : `feat: …`, `fix: …`, `docs: …`, `test: …`, `refactor: …`.
- Avant d'ouvrir une PR : `git pull --rebase origin main`, tests verts, notebooks concernés ré-exécutés.
- Une PR = un lot (ou une partie cohérente), relue par un autre membre avant fusion.
- Conflit sur un fichier partagé : garder les deux sections, ne pas écraser.

## 9. Commandes utiles

```powershell
python -m pitchgraph.pipeline              # Phase A (mode course)
python -m pitchgraph.pipeline --mode full  # saison complète (V2+ uniquement)
python -m pitchgraph.analysis.eda          # figures Phase B
python -m pitchgraph.models.train          # Phase C
python -m pytest -q                        # tests
ruff check src tests                       # style
jupyter nbconvert --to notebook --execute --inplace notebooks/02_eda_features.ipynb
```

Commandes à créer par les lots restants (voir `docs/PLAN_TRAVAIL.md`) : `python -m pitchgraph.graph.import_neo4j`, `python -m pitchgraph.graph.queries`, `streamlit run app/Accueil.py`.

## 10. Avant de terminer une tâche (checklist agent)

- [ ] La tâche respecte le lot et ses fichiers (`docs/PLAN_TRAVAIL.md`).
- [ ] Aucun paramètre en dur, aucune donnée / modèle / secret ajouté à Git.
- [ ] Tests ajoutés pour la nouvelle logique ; `python -m pytest -q` passe ; `ruff check src tests` propre.
- [ ] Notebook concerné ré-exécuté avec ses sorties.
- [ ] README mis à jour si une commande ou un livrable change.
- [ ] Les interfaces partagées (section « Contrats » du plan) sont respectées à la lettre ; toute modification d'interface est signalée dans la PR.
