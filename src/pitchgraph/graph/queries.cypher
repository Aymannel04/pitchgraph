// q1_top_shooters
// Volume de tirs ; les clubs sont agrégés séparément pour ne pas multiplier les tirs.
MATCH (p:Player)-[:PLAYS_FOR]->(t:Team)
WITH p, t ORDER BY t.name
WITH p, collect(t.name) AS clubs
MATCH (p)-[:TAKES_SHOT]->(s:Shot)
WITH p, clubs, count(s) AS shots
RETURN p.name AS player,
       reduce(names = '', club IN clubs | names + CASE WHEN names = '' THEN '' ELSE ', ' END + club) AS team, shots
ORDER BY shots DESC, player ASC LIMIT $limit;

// q2_top_xg
// Qualité cumulée des occasions et buts observés, sans confondre les deux.
MATCH (p:Player)-[:PLAYS_FOR]->(t:Team)
WITH p, t ORDER BY t.name
WITH p, collect(t.name) AS clubs
MATCH (p)-[:TAKES_SHOT]->(s:Shot)
WITH p, clubs, sum(s.understat_xg) AS xg_total, count(s) AS shots, sum(s.is_goal) AS goals
RETURN p.name AS player,
       reduce(names = '', club IN clubs | names + CASE WHEN names = '' THEN '' ELSE ', ' END + club) AS team,
       xg_total, shots, goals
ORDER BY xg_total DESC, player ASC LIMIT $limit;

// q3_top_assisters
// ASSISTS signifie dernière passe avant un tir, même sans but.
MATCH (p:Player)-[:PLAYS_FOR]->(t:Team)
WITH p, t ORDER BY t.name
WITH p, collect(t.name) AS clubs
MATCH (p)-[:ASSISTS]->(s:Shot)
WITH p, clubs, count(s) AS assists, sum(s.understat_xg) AS xg_assisted
RETURN p.name AS player,
       reduce(names = '', club IN clubs | names + CASE WHEN names = '' THEN '' ELSE ', ' END + club) AS team,
       assists, xg_assisted
ORDER BY assists DESC, xg_assisted DESC, player ASC LIMIT $limit;

// q4_team_xg_mean
// Shot.team conserve l'équipe historique du CSV, y compris après un transfert.
MATCH (s:Shot)-[:OCCURS_IN]->(m:Match)
RETURN s.team AS team, count(s) AS shots, avg(s.understat_xg) AS xg_mean, count(DISTINCT m) AS matches
ORDER BY xg_mean DESC, team ASC LIMIT $limit;

// q5_dangerous_zones
// Toutes les zones sont conservées, indépendamment du paramètre limit.
MATCH (s:Shot)-[:LOCATED_IN]->(z:Zone)
RETURN z.name AS zone, z.zone_3 AS zone_3, count(s) AS shots,
       avg(s.understat_xg) AS xg_mean, sum(s.understat_xg) AS xg_total, sum(s.is_goal) AS goals
ORDER BY xg_mean DESC, zone ASC;

// b1_duos
// Relation dérivée entre passeur et tireur ; pas un réseau complet de passes.
MATCH (a:Player)-[r:ASSISTED_TO]->(p:Player)
RETURN a.name AS assister, p.name AS shooter, r.n AS shots, r.xg AS xg
ORDER BY xg DESC, assister ASC, shooter ASC LIMIT $limit;

// b2_over_under
// Écart descriptif dans cet échantillon, pas une mesure certaine du talent.
MATCH (p:Player)-[:PLAYS_FOR]->(t:Team)
WITH p, t ORDER BY t.name
WITH p, collect(t.name) AS clubs
MATCH (p)-[:TAKES_SHOT]->(s:Shot)
WITH p, clubs, sum(s.is_goal) AS goals, sum(s.understat_xg) AS xg_total
RETURN p.name AS player,
       reduce(names = '', club IN clubs | names + CASE WHEN names = '' THEN '' ELSE ', ' END + club) AS team,
       goals, xg_total, goals - xg_total AS goals_minus_xg
ORDER BY goals_minus_xg DESC, player ASC LIMIT $limit;

// b3_team_situation
// Profil complet : aucune limite top-N sur les situations.
MATCH (s:Shot)-[:HAS_SITUATION]->(situation:Situation)
RETURN s.team AS team, situation.name AS situation, count(s) AS shots, avg(s.understat_xg) AS xg_mean
ORDER BY team ASC, shots DESC, situation ASC;
