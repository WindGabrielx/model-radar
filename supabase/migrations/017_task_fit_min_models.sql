-- 017_task_fit_min_models.sql — a percentile needs at least 3 models with the benchmark (§7 "Task fit").
-- With two models 016 gave 100 and 0, which reads as a real gap when it is only an order. Same columns as 016.
CREATE OR REPLACE VIEW mart.v_task_benchmark AS
WITH best AS (
    SELECT DISTINCT ON (b.model_id, b.source, b.benchmark) b.*
    FROM mart.v_benchmark_score_latest b
    WHERE b.status <> 'retired'
    ORDER BY b.model_id, b.source, b.benchmark, b.sample_size DESC NULLS LAST, b.score DESC
)
SELECT e.task_id, e.role, e.source, e.benchmark, b.snapshot_date, b.model_id, b.model_name, b.vendor_id, b.status,
       b.display_name, b.score, b.win_rate, b.sample_size, b.score_stddev, b.cost_per_task, b.measured_at,
       count(*) OVER w AS n_models,
       CASE WHEN count(*) OVER w >= 3 THEN 100 * percent_rank() OVER (w ORDER BY b.score) END AS pct
FROM core.dim_task_evidence e
JOIN best b ON b.source = e.source AND b.benchmark = e.benchmark
WHERE e.role IN ('primary', 'supporting')
WINDOW w AS (PARTITION BY e.task_id, e.source, e.benchmark);
