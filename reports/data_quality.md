# Rapport de qualité des données

Généré le 2026-12-04 03:20 UTC · mode `course` · graine 42

## 1. Sources

Statistiques Understat, distribuées au format CSV par xGTables (distributeur indépendant, non officiel).

| fichier | lignes | téléchargé | url | sha256 |
|---|---|---|---|---|
| shots | 9878 | 2026-12-04T03:19:04+00:00 | https://www.xgtables.io/history/epl/2024/shots.csv | 7325d5a88712 |
| fixtures | 380 | 2026-12-04T03:19:05+00:00 | https://www.xgtables.io/history/epl/2024/fixtures.csv | a8b81da53d32 |
| players | 562 | 2026-12-04T03:19:05+00:00 | https://www.xgtables.io/history/epl/2024/players.csv | b9597487d66f |

## 2. Exploration initiale (questions A.2)

- Tirs disponibles : **9878**
- Joueurs ayant tiré : **458**
- Matchs représentés : **380**
- Situations de jeu : DirectFreekick, FromCorner, OpenPlay, Penalty, SetPiece
- xG minimal : 0.0000 · xG maximal : 0.9793
- Valeurs manquantes : `assisted_by` = 2501, `last_action` = 1134

## 3. Nettoyage

| step | before | after | removed | detail |
|---|---|---|---|---|
| doublons exacts | 9878 | 9878 | 0 | lignes strictement identiques |
| doublons shot_id | 9878 | 9878 | 0 | un seul enregistrement par identifiant de tir |
| champs obligatoires manquants | 9878 | 9878 | 0 | fixture_id, shot_id, player_id, minute, x, y, understat_xg, side, result, situation, shot_type |
| valeurs incohérentes | 9878 | 9878 | 0 | x, y, xG dans [0, 1], minute dans [0, 130], side dans {h, a} |
| buts contre son camp | 9878 | 9844 | 34 | séparés : pas des tirs, conservés pour reconstituer le score |

Traitement des valeurs manquantes :

- `assisted_by` absent : tir sans passeur identifié. C'est une information, pas une erreur : conservé, `has_assist = False`.
- `last_action` absent : remplacé par la catégorie `Unknown` pour ne perdre aucun tir.
- Les buts contre son camp (`OwnGoal`) ne sont pas des tirs : exclus de l'analyse et du modèle, mais utilisés pour reconstituer le score.

## 4. Jointures

- Tirs sans match correspondant : 0
- Scores reconstitués depuis les tirs identiques à `fixtures.csv` : 100.0 %
- Passes décisives : 7377, rattachées à un `player_id` : 7377
- Passeurs non résolus : aucun
- Joueurs ayant changé de club en cours de saison : 12

## 5. Échantillon

- Méthode : matchs entiers tirés au hasard jusqu'à atteindre la cible, couverture des équipes garantie (graine 42, cible 1500 tirs)
- Résultat : **1528 tirs**, 60 matchs, 20/20 équipes, 328 joueurs

Diversité : répartition (%) dans l'échantillon comparée à la saison complète.

**situation**

| situation | saison | échantillon |
|---|---|---|
| OpenPlay | 74.1 | 73.7 |
| FromCorner | 16.3 | 16.1 |
| SetPiece | 6.0 | 6.4 |
| DirectFreekick | 2.7 | 2.9 |
| Penalty | 0.8 | 0.9 |

**shot_type**

| shot_type | saison | échantillon |
|---|---|---|
| RightFoot | 48.9 | 50.9 |
| LeftFoot | 33.3 | 31.5 |
| Head | 17.5 | 17.5 |
| OtherBodyPart | 0.3 | 0.2 |

**zone**

| zone | saison | échantillon |
|---|---|---|
| central_box | 36.5 | 34.8 |
| edge_of_box | 22.8 | 23.8 |
| wide_box | 20.5 | 21.3 |
| long_range | 11.1 | 11.6 |
| six_yard_box | 9.1 | 8.6 |

**game_state**

| game_state | saison | échantillon |
|---|---|---|
| drawing | 44.4 | 43.2 |
| trailing | 29.7 | 29.6 |
| leading | 25.9 | 27.2 |

**understat_xg**

| xG | saison | échantillon |
|---|---|---|
| count | 9844.0 | 1528.0 |
| mean | 0.1256 | 0.1219 |
| std | 0.1676 | 0.1682 |
| min | 0.0061 | 0.0068 |
| 25% | 0.032 | 0.032 |
| 50% | 0.0598 | 0.0572 |
| 75% | 0.111 | 0.1057 |
| max | 0.9793 | 0.9583 |

## 6. Fichier produit

- `data/processed/football_shots.csv` : 1528 lignes, 36 colonnes
- Colonnes : `shot_id`, `fixture_id`, `understat_id`, `date`, `match`, `side`, `is_home`, `team`, `opponent`, `minute`, `half`, `minute_bucket`, `player_id`, `player`, `assisted_by`, `assister_id`, `has_assist`, `x`, `y`, `dist_x`, `dist_y`, `distance`, `angle`, `angle_deg`, `zone`, `zone_3`, `situation`, `shot_type`, `last_action`, `team_goals_before`, `opp_goals_before`, `score_diff`, `game_state`, `result`, `is_goal`, `understat_xg`
