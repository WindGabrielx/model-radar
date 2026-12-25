-- 018_sentiment_by_story.sql — which HN threads drive a vendor's 30-day sentiment (§7 Sentiment score).
-- A few large threads (e.g. a research result or an account ban) can carry most of a vendor's comments;
-- the dashboard lists them so the score can be read in context.
CREATE OR REPLACE VIEW mart.v_sentiment_story_30d AS
SELECT s.vendor_id, v.name AS vendor_name, d.story_id, max(d.story_title) AS story_title,
       count(*) AS n,
       avg(CASE s.polarity WHEN 'positive' THEN 1 WHEN 'negative' THEN -1 ELSE 0 END)::numeric AS score,
       count(*)::numeric / sum(count(*)) OVER (PARTITION BY s.vendor_id) AS share_of_vendor
FROM core.fact_comment_sentiment s
JOIN core.dim_comment d USING (comment_id)
JOIN core.dim_vendor v USING (vendor_id)
WHERE s.aspect = 'overall' AND s.published_at > now() - interval '30 days'
GROUP BY s.vendor_id, v.name, d.story_id;

GRANT SELECT ON mart.v_sentiment_story_30d TO streamlit_ro;
