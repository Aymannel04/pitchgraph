# Rapport de qualité des données

Généré le 2026-12-04 13:15 UTC · mode `full` · graine 42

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

Mode `full` : saison complète, pas d'échantillonnage.

## 6. Fichier produit

- `data/processed/football_shots_full.csv` : 9844 lignes, 36 colonnes
- Colonnes : `shot_id`, `fixture_id`, `understat_id`, `date`, `match`, `side`, `is_home`, `team`, `opponent`, `minute`, `half`, `minute_bucket`, `player_id`, `player`, `assisted_by`, `assister_id`, `has_assist`, `x`, `y`, `dist_x`, `dist_y`, `distance`, `angle`, `angle_deg`, `zone`, `zone_3`, `situation`, `shot_type`, `last_action`, `team_goals_before`, `opp_goals_before`, `score_diff`, `game_state`, `result`, `is_goal`, `understat_xg`
