SELECT build, map, creature, COUNT(*) AS sessions,
       SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END) AS wins,
       SUM(CASE WHEN outcome='loss' THEN 1 ELSE 0 END) AS losses,
       SUM(CASE WHEN outcome='abandoned' THEN 1 ELSE 0 END) AS abandoned,
       ROUND(100.0 * SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END) /
             NULLIF(SUM(CASE WHEN outcome IN ('win','loss') THEN 1 ELSE 0 END),0),2) AS win_rate,
       ROUND(AVG(duration),3) AS mean_duration,
       ROUND(SUM(damage) / SUM(duration),3) AS weighted_dps,
       SUM(damage) AS total_damage, SUM(deaths) AS deaths
FROM session_metrics
WHERE (:build IS NULL OR build=:build)
GROUP BY build,map,creature
HAVING COUNT(*) >= :minimum_sessions
ORDER BY build,map,creature;
