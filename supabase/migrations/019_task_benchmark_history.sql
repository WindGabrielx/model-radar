-- 019_task_benchmark_history.sql — the task-fit percentile for every stored /benchmarks snapshot, not only the
-- latest (§7 "Task fit"). Lets "Pick a model by task" show whether a recommendation holds over time, so a reader
-- can check it is not one lucky day. Same rules as 017: models of the 5 vendors that are not retired today, best
-- Design Arena variant (most matches), percentile only with >= 3 models per benchmark and snapshot.
CREATE OR REPLACE VIEW mart.v_task_benchmark_history AS
WITH b AS (
    SELECT f.snapshot_date, f.source, f.benchmark, f.score, f.sample_size, f.display_name,
           coalesce(f.model_id, (SELECT a.model_id FROM core.map_model_alias a
                                 WHERE a.alias = f.model_permaslug
                                   AND a.alias_source IN ('permaslug', 'openrouter_id') LIMIT 1)) AS mid
    FROM core.fact_benchmark_score f
    WHERE f.score IS NOT NULL
),
best AS (
    SELECT DISTINCT ON (b.snapshot_date, b.mid, b.source, b.benchmark) b.*, m.vendor_id
    FROM b
    JOIN core.dim_model m ON m.model_id = b.mid
    LEFT JOIN mart.v_model_status s ON s.model_id = b.mid
    WHERE coalesce(s.status, 'active') <> 'retired'
    ORDER BY b.snapshot_date, b.mid, b.source, b.benchmark, b.sample_size DESC NULLS LAST, b.score DESC
)
SELECT e.task_id, e.source, e.benchmark, x.snapshot_date, x.mid AS model_id, x.vendor_id, x.score, x.sample_size,
       count(*) OVER w AS n_models,
       CASE WHEN count(*) OVER w >= 3 THEN 100 * percent_rank() OVER (w ORDER BY x.score) END AS pct
FROM core.dim_task_evidence e
JOIN best x ON x.source = e.source AND x.benchmark = e.benchmark
WHERE e.role = 'primary'
WINDOW w AS (PARTITION BY e.task_id, e.source, e.benchmark, x.snapshot_date);

GRANT SELECT ON mart.v_task_benchmark_history TO streamlit_ro;
