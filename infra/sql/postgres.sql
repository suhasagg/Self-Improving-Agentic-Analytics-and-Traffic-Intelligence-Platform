CREATE TABLE IF NOT EXISTS analytics_audit (
 id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 ts BIGINT NOT NULL, subject_hash TEXT NOT NULL, tenant TEXT NOT NULL,
 role TEXT NOT NULL, action TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_tenant_time ON analytics_audit(tenant,ts);
