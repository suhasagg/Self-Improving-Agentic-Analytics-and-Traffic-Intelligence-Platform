-- Execute within an explicitly provisioned tenant dataset.
CREATE TABLE IF NOT EXISTS agent_daily (
 day DATE, platform STRING, workflow STRING, started INT64, invoked INT64,
 completed INT64, converted INT64, calls INT64, errors INT64, duration_ms INT64,
 tokens INT64, cost_micros INT64, revision INT64
) PARTITION BY day CLUSTER BY platform, workflow;
CREATE OR REPLACE VIEW agent_daily_latest AS
 SELECT * EXCEPT(rn) FROM (
 SELECT *, ROW_NUMBER() OVER (PARTITION BY day,platform,workflow ORDER BY revision DESC) rn
 FROM agent_daily
 ) WHERE rn=1;
