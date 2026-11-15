WITH cohort AS (
    SELECT build,map,creature,COUNT(*) AS sessions,
           SUM(damage)/SUM(duration) AS dps,
           100.0*SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END)/
             NULLIF(SUM(CASE WHEN outcome IN ('win','loss') THEN 1 ELSE 0 END),0) AS win_rate
    FROM session_metrics
    WHERE build IN (:before,:after)
    GROUP BY build,map,creature
)
SELECT old.map,old.creature,old.sessions AS before_sessions,new.sessions AS after_sessions,
       ROUND(old.dps,3) AS before_dps,ROUND(new.dps,3) AS after_dps,
       ROUND(new.dps-old.dps,3) AS dps_delta,
       ROUND(100.0*(new.dps-old.dps)/NULLIF(old.dps,0),2) AS dps_change_percent,
       ROUND(new.win_rate-old.win_rate,2) AS win_rate_delta_points
FROM cohort old JOIN cohort new ON old.map=new.map AND old.creature=new.creature
WHERE old.build=:before AND new.build=:after
  AND old.sessions>=:minimum_sessions AND new.sessions>=:minimum_sessions
ORDER BY old.map,old.creature;
