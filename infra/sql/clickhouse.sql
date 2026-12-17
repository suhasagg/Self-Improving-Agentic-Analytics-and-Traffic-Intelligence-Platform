-- Dedicated database and identity per authorized tenant. Revision must be monotonic.
CREATE TABLE IF NOT EXISTS agent_daily (
 day Date, platform LowCardinality(String), workflow LowCardinality(String),
 started UInt64, invoked UInt64, completed UInt64, converted UInt64,
 calls UInt64, errors UInt64, duration_ms UInt64, tokens UInt64, cost_micros UInt64,
 revision UInt64
) ENGINE=ReplacingMergeTree(revision)
PARTITION BY toYYYYMM(day) ORDER BY (day,platform,workflow);
CREATE VIEW IF NOT EXISTS agent_daily_latest AS SELECT * FROM agent_daily FINAL;
