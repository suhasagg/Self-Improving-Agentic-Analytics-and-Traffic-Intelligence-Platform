-- Flink SQL template; substitute dedicated TLS/SASL Kafka properties using secret-managed configuration.
-- Consume only schema-validated aggregate snapshots; use a separate topic per tenant.
CREATE TABLE aggregate_revisions (
  `day` STRING, platform STRING, workflow STRING,
  started BIGINT, invoked BIGINT, completed BIGINT, converted BIGINT,
  calls BIGINT, errors BIGINT, duration_ms BIGINT, tokens BIGINT, cost_micros BIGINT,
  revision BIGINT
) WITH (
 'connector'='kafka','topic'='analytics-aggregate-revisions',
 'properties.bootstrap.servers'='kafka:9092','properties.group.id'='analytics-flink',
 'scan.startup.mode'='earliest-offset','format'='json','json.fail-on-missing-field'='true'
);
CREATE TABLE latest_aggregates (
  `day` STRING, platform STRING, workflow STRING,
  started BIGINT, invoked BIGINT, completed BIGINT, converted BIGINT,
  calls BIGINT, errors BIGINT, duration_ms BIGINT, tokens BIGINT, cost_micros BIGINT,
  revision BIGINT, PRIMARY KEY (`day`, platform, workflow) NOT ENFORCED
) WITH (
 'connector'='upsert-kafka','topic'='analytics-aggregate-latest',
 'properties.bootstrap.servers'='kafka:9092','key.format'='json','value.format'='json'
);
INSERT INTO latest_aggregates
 SELECT `day`,platform,workflow,started,invoked,completed,converted,calls,errors,duration_ms,tokens,cost_micros,revision
 FROM (SELECT *,ROW_NUMBER() OVER(PARTITION BY `day`,platform,workflow ORDER BY revision DESC) rn
 FROM aggregate_revisions WHERE started>=20 AND started>=invoked AND invoked>=completed
 AND completed>=converted AND converted>=0 AND calls>=invoked AND errors>=0 AND calls>=errors
 AND duration_ms>=0 AND tokens>=0 AND cost_micros>=0 AND revision>0
 AND platform IN ('Gemini','ChatGPT','Claude','Copilot','Enterprise','Other')
 AND workflow IN ('research','support','commerce','productivity')) WHERE rn=1;
