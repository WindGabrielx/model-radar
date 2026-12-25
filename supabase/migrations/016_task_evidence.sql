-- 016_task_evidence.sql — "which model for which task" (CLAUDE.md §7 "Task fit", §9.4)
--
-- Every benchmark row OpenRouter /benchmarks returns, in one long table (one row per model x benchmark):
--   artificial-analysis : *_index scores (0-100)              e.g. engineering_index, legal_index
--   design-arena        : Elo + win rate from head-to-head public votes, per category (codecategories, website, image …)
--   openrouter          : accuracy (0-1) on OpenRouter-run evals (gpqa_diamond, tau_bench_verified_airline, search_*)
-- fact_benchmark_snapshot keeps the Artificial Analysis quality used by the value score; it is unchanged.
CREATE TABLE IF NOT EXISTS core.fact_benchmark_score (
    snapshot_date   date NOT NULL,
    source          text NOT NULL,              -- artificial-analysis | design-arena | openrouter
    model_permaslug text NOT NULL,
    benchmark       text NOT NULL,              -- index name | Design Arena category | OpenRouter benchmark_type
    model_id        text REFERENCES core.dim_model,
    display_name    text NOT NULL DEFAULT '',   -- variant: Design Arena lists e.g. "(Thinking)", "2K" under one slug
    score           numeric NOT NULL,           -- index points | Elo | accuracy 0-1 (higher is better for all)
    win_rate        numeric,                    -- Design Arena, percent
    sample_size     integer,                    -- Design Arena matches | OpenRouter tasks
    score_stddev    numeric,
    cost_per_task   numeric,                    -- OpenRouter evals, USD
    measured_at     timestamptz,                -- OpenRouter evals: last_run_timestamp
    extra           jsonb,
    loaded_at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (snapshot_date, source, model_permaslug, benchmark, display_name)
);
CREATE INDEX IF NOT EXISTS fact_benchmark_score_model ON core.fact_benchmark_score (model_id);

-- Which evidence counts for which task. Loaded from seed/task_evidence.csv (the file is the full list).
--   role = primary   : a quality benchmark; ranks models for the task
--          supporting: a related quality benchmark; shown, not ranked
--          usage     : an OpenRouter task tag (what people use, not how good it is)
--          opinion   : an HN sentiment aspect (§8.3)
CREATE TABLE IF NOT EXISTS core.dim_task_evidence (
    task_id    text NOT NULL,
    source     text NOT NULL,                   -- artificial-analysis | design-arena | openrouter | openrouter_tasks | hn_sentiment
    benchmark  text NOT NULL,
    role       text NOT NULL CHECK (role IN ('primary', 'supporting', 'usage', 'opinion')),
    task_order smallint NOT NULL,
    evidence   text NOT NULL CHECK (evidence IN ('strong', 'medium', 'weak')),   -- per task, same on every row
    PRIMARY KEY (task_id, source, benchmark)
);

-- Latest snapshot of each source, mapped to our models (5 vendors only, via dim_model).
CREATE OR REPLACE VIEW mart.v_benchmark_score_latest AS
-- model_id falls back to the alias table at read time, so a mapping added later also covers older rows.
WITH last AS (SELECT source, max(snapshot_date) AS snapshot_date FROM core.fact_benchmark_score GROUP BY source),
b AS (
    SELECT f.*, coalesce(f.model_id, (SELECT a.model_id FROM core.map_model_alias a
                                      WHERE a.alias = f.model_permaslug
                                        AND a.alias_source IN ('permaslug', 'openrouter_id') LIMIT 1)) AS mid
    FROM core.fact_benchmark_score f JOIN last l USING (source, snapshot_date)
)
SELECT b.snapshot_date, b.source, b.benchmark, b.mid AS model_id, m.name AS model_name, m.vendor_id, m.output_type,
       coalesce(s.status, 'active') AS status, b.display_name, b.score, b.win_rate, b.sample_size, b.score_stddev,
       b.cost_per_task, b.measured_at
FROM b
JOIN core.dim_model m ON m.model_id = b.mid
LEFT JOIN mart.v_model_status s ON s.model_id = b.mid;

-- Quality evidence per task x model x benchmark. pct = percentile of the score among the models still
-- available (not retired) that have this benchmark: 100 = best, 0 = worst. When several variants of one model
-- have a score (Design Arena "(Thinking)", "2K"), the one with the most matches counts: the most votes, and it is
-- usually the variant named after the model itself.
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
       CASE WHEN count(*) OVER w > 1 THEN 100 * percent_rank() OVER (w ORDER BY b.score) END AS pct
FROM core.dim_task_evidence e
JOIN best b ON b.source = e.source AND b.benchmark = e.benchmark
WHERE e.role IN ('primary', 'supporting')
WINDOW w AS (PARTITION BY e.task_id, e.source, e.benchmark);

-- Share of each task's OpenRouter requests that went to a model, last 7-day window.
-- OpenRouter lists the top 10 models per task tag, so a model outside the top 10 shows no share (not zero).
CREATE OR REPLACE VIEW mart.v_task_usage AS
WITH latest AS (SELECT * FROM core.fact_task_share WHERE as_of = (SELECT max(as_of) FROM core.fact_task_share)),
tags AS (
    SELECT e.task_id, l.as_of, l.task_tag, l.usage_share
    FROM core.dim_task_evidence e JOIN latest l ON l.task_tag = e.benchmark
    WHERE e.role = 'usage'
),
flat AS (
    SELECT t.task_id, t.as_of, t.task_tag, t.usage_share, x->>'id' AS model_permaslug,
           (x->>'tag_usage_share')::numeric AS tag_usage_share
    FROM tags t CROSS JOIN LATERAL jsonb_array_elements(
        (SELECT top_models FROM latest WHERE task_tag = t.task_tag)) x
)
SELECT f.task_id, max(f.as_of) AS as_of, a.model_id, m.name AS model_name, m.vendor_id,
       sum(f.usage_share * f.tag_usage_share) / (SELECT sum(usage_share) FROM tags t WHERE t.task_id = f.task_id)
           AS task_usage_share
FROM flat f
JOIN core.map_model_alias a ON a.alias = f.model_permaslug AND a.alias_source IN ('permaslug', 'openrouter_id')
JOIN core.dim_model m ON m.model_id = a.model_id
GROUP BY f.task_id, a.model_id, m.name, m.vendor_id;

-- One row per task x model: fit score = mean percentile over the task's primary benchmarks the model has.
-- coverage = how many of those benchmarks it has; a score from one benchmark out of four is weaker evidence.
CREATE OR REPLACE VIEW mart.v_task_fit AS
WITH t AS (
    SELECT task_id, min(task_order) AS task_order, min(evidence) AS evidence,
           count(*) FILTER (WHERE role = 'primary') AS n_primary
    FROM core.dim_task_evidence GROUP BY task_id
),
fit AS (
    SELECT task_id, model_id, avg(pct) AS fit_score, count(pct) AS n_primary_with_data,
           sum(sample_size) AS sample_size, max(snapshot_date) AS as_of
    FROM mart.v_task_benchmark WHERE role = 'primary'
    GROUP BY task_id, model_id
)
SELECT t.task_id, t.task_order, t.evidence, t.n_primary, f.model_id, f.fit_score, f.n_primary_with_data,
       f.sample_size, f.as_of
FROM t JOIN fit f USING (task_id);

-- The evidence map itself, so the page can show which benchmarks each task uses.
CREATE OR REPLACE VIEW mart.v_task_evidence AS
SELECT task_id, task_order, evidence, role, source, benchmark FROM core.dim_task_evidence;

GRANT SELECT ON mart.v_benchmark_score_latest, mart.v_task_benchmark, mart.v_task_usage, mart.v_task_fit,
    mart.v_task_evidence TO streamlit_ro;
