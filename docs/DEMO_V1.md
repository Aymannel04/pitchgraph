# Démonstration PitchGraph V1

Avant la soutenance, lancer Neo4j et Streamlit, puis vérifier que l’accueil affiche 1 528 tirs et 60 matchs. Les commandes d’installation et de lancement figurent dans le [README](../README.md).

| Temps | Écran | Démonstration |
|---|---|---|
| 0:00 à 0:45 | Dashboard | Présenter les données Understat, l’échantillonnage par matchs entiers et le classement par xG cumulé. |
| 0:45 à 1:45 | Shot Analysis | Sélectionner Liverpool puis Mohamed Salah. Montrer la répartition des tirs sur le terrain et expliquer le rôle de la distance et de l’angle. |
| 1:45 à 2:45 | xG Prediction | Estimer le tir proposé, puis calculer la carte de chaleur. Expliquer que la cible du modèle est le xG d’Understat. |
| 2:45 à 4:00 | Knowledge Graph | Exécuter le classement par xG cumulé puis explorer le réseau de Salah. Expliquer la relation entre le passeur, le tir et le match. |
| 4:00 à 5:00 | Neo4j Browser | Montrer le schéma et la requête Q2. Expliquer la vérification des huit résultats avec NetworkX et le périmètre de l’échantillon. |

Si Neo4j est indisponible, sélectionner NetworkX dans la page Knowledge Graph et montrer les captures de Neo4j Browser dans `reports/figures/graph/`.
