# Self-Improving Agentic Analytics and Traffic Intelligence Platform

A privacy-preserving first-party analytics reference implementation for teams operating
AI-enabled applications. It measures authorized **aggregate** agent activity,
rather than tracking individual people, inspecting network traffic, or identifying
agents across third-party services. It is independent of Google Analytics and is not
an official Google or Adobe product.

## What problem does this solve?

GA-style acquisition analytics can describe visits attributed to AI assistants.
Application operators also need to understand whether their own agent workflows
complete, convert, consume excess resources, or experience reliability issues.
This project provides an aggregate reporting model, a read-only dashboard, a
validated import pipeline, and evidence-linked recommendations with operator review.

## Quick start

Requires Python 3.12. In a virtual environment:

```bash
pip install -r requirements.txt
python -m agent_analytics --db data/demo.sqlite demo
ANALYTICS_DB=data/demo.sqlite uvicorn agent_analytics.web:app --host 127.0.0.1 --port 8080
```

Open http://127.0.0.1:8080. The demo uses 30 days of generated data, six platform
categories and four workflow categories (720 aggregate rows). Use a new database
for actual telemetry. The demo command refuses to overwrite a database.

Run automated tests:

```bash
pip install httpx
python -m unittest discover -s tests -v
```

## System architecture

```mermaid
flowchart LR
  A[Authorized application aggregates] --> B[Operator JSON import]
  B --> C[Schema validation and cohort floor]
  C --> D[(SQLite WAL)]
  D --> E[Consistent reporting snapshot]
  E --> F[Read-only FastAPI endpoint]
  F --> G[Browser dashboard]
  E --> H[Deterministic evaluation rules]
  H --> I[Proposed improvements]
  I --> J[Operator review CLI]
  J --> K[(Decision history)]
  K --> G
```

The ingestion boundary is deliberately offline: applications produce summaries of
their own consented telemetry and a trusted operator imports them. There is no
packet capture, browser fingerprinting, third-party reconnaissance, credential
collection, raw prompts, or automated operational remediation.

### Layers and modules

| Layer | Module | Responsibility |
|---|---|---|
| Domain | agent_analytics/core.py | Validation, transactional storage, reports, evaluation, review history |
| Operator | agent_analytics/__main__.py | Import, synthetic data, report export, review decisions |
| API | agent_analytics/web.py | Read-only report API, dashboard delivery, optional service token |
| Dashboard | agent_analytics/static/ | Original HTML/CSS/JavaScript reports; no remote scripts |
| Agent topology | agent_analytics/workflow.py | Optional LangGraph aggregate-analysis and review-gate nodes |
| Deployment | Dockerfile | Non-root, single-instance container |
| Verification | tests/test_core.py | Automated domain and API tests |
| Screenshots | scripts/capture_dashboard.py | Playwright report capture and smoke checks |

## Data model and ingestion

A daily record identifies a coarse cohort using UTC calendar date, a platform
category and a workflow category. It contains counters rather than identities.
The platform label represents **application-reported attribution**, not
cryptographically verified identity. Upstream instrumentation must make its own
consent, accounting and categorization decisions before export.

| Field | Semantics |
|---|---|
| day | UTC calendar date, YYYY-MM-DD |
| platform | Gemini, ChatGPT, Claude, Copilot, Enterprise or Other |
| workflow | research, support, commerce or productivity |
| started | Unique task starts under the upstream cohort definition |
| invoked | Started tasks that reached the first tool invocation |
| completed | Invoked tasks that completed successfully |
| converted | Completed tasks that met a defined business outcome |
| calls | Total tool calls, including unsuccessful calls |
| errors | Failed tool calls |
| duration_ms | Sum of all tool call durations in milliseconds |
| tokens | Aggregate input plus output token count |
| cost_micros | Reported cost in USD millionths |

Example `aggregates.json`:

```json
[
  {
    "day": "2026-12-17", "platform": "Gemini", "workflow": "research",
    "started": 120, "invoked": 110, "completed": 99, "converted": 40,
    "calls": 260, "errors": 7, "duration_ms": 182000,
    "tokens": 85000, "cost_micros": 1250000
  }
]
```

```bash
python -m agent_analytics --db data/analytics.sqlite import aggregates.json
python -m agent_analytics --db data/analytics.sqlite report --start 2026-12-01 --end 2026-12-17
```

Validation rejects unknown fields, small cohorts (fewer than 20 starts), negative
counters, inconsistent funnel stages, duplicate cohort keys in the same file,
and oversized imports. Every batch is validated before one SQLite transaction.
The unique key (day, platform, workflow) makes an identical import idempotent.
A correction replaces the complete cohort snapshot; it is not an additive
delta. Coordinate operators to prevent stale snapshot overwrites. Upstream
producers must ensure disjoint task cohorts and consistent call accounting.

SQLite WAL supports concurrent readers with a single writer. Reports run in one
read transaction. This implementation is single-tenant and single-instance.
The cohort floor is data minimization, not a formal differential privacy
guarantee: rare outcomes and differences across report periods may still be
sensitive. Restrict access and set stronger publication rules as appropriate.

## Dashboard and reports

The dashboard includes date and platform filtering. All figures derive from
the same snapshot and the filter applies to every metric. No figures are
invented at runtime; a demo database is intentionally synthetic.

| Report | What it displays | Interpretation |
|---|---|---|
| Activity overview | Task starts, completion rate, conversion rate, total reported cost | Business activity and outcomes |
| Daily trend | Starts and completions by UTC day | Changes in volume over time |
| Acquisition | Starts by reported platform | Source mix, not verified agent identity |
| Journeys | Started → invoked → completed → converted | Funnel dropoff; not reconstruction of individual user journeys |
| Workflow outcomes | Starts and completion rate by workflow | Compare workload quality across aggregate categories |
| Resource usage | Calls, error percentage, mean latency, tokens, cost | Reliability and cost trends |
| Evaluation insights | Threshold findings and approval status | Evidence-based recommendations |
| Review history | Rule, decision and timestamp | Local operator governance |

Metric definitions:

- Completion rate = completed / started × 100.
- Conversion rate = converted / started × 100.
- Error rate = errors / calls × 100.
- Mean call latency = sum(duration_ms) / calls.
- Cost (USD) = sum(cost_micros) / 1,000,000.

Rates are computed from summed numerators and denominators, not averages of
cohort percentages. Zero denominators return zero; the UI explicitly indicates
when the selection has no task starts. Mean latency is not p95 or p99.

## Agent topology and self-improvement

```mermaid
flowchart TD
 A[Read current aggregate report] --> B[Analysis node]
 B --> C[Review gate]
 C -->|Findings| D[Proposed changes]
 C -->|No findings| E[End]
 D --> F[Human evaluates evidence]
 F --> G[Approve or reject]
 G --> H[Append local review record]
 H --> I[Separate controlled release process]
```

The default evaluator is deterministic. It emits a completion review when
completion is below 85%, reliability review when the aggregate error rate exceeds
3%, and efficiency review when mean latency exceeds 1,000 ms. These are
illustrative thresholds, not universal service-level objectives. Evaluation
requires at least 100 starts; call-related recommendations also require 100 calls.
Each proposal carries a stable ID derived from the report window, selected
platform, rule and measured evidence. An operator may review a currently
matching unfiltered report through the local CLI:

```bash
python -m agent_analytics --db data/analytics.sqlite report --start 2026-12-01 --end 2026-12-17
# Substitute an actual ID returned by the report.
python -m agent_analytics --db data/analytics.sqlite review --start 2026-12-01 --end 2026-12-17 --id PROPOSAL_ID --decision approved --rationale "Reviewed approved aggregate evaluation."
```

Approval records a decision; it does not mutate source, prompts, infrastructure,
thresholds or traffic policies. Repeated decisions for the same ID are rejected.
The next version of a workflow should be evaluated separately against a
representative benchmark; deploy via human-controlled release and rollback.
This is a bounded improvement feedback workflow rather than autonomous
self-modification or automatic model training.

Optional LangGraph adapter:

```bash
pip install -r requirements-workflow.txt
```

```python
from datetime import date
from pathlib import Path
from agent_analytics.core import report
from agent_analytics.workflow import build_graph
result = report(Path("data/analytics.sqlite"), date(2026,12,1), date(2026,12,17))
state = build_graph().invoke({"report": result})
print(state["findings"], state["review_required"])
```

This graph is a two-node workflow, not a fleet of independently acting agents.
The optional dependency was not installed in the initial test environment, so
the LangGraph runtime was not integration-tested there.

### Knowledge and graph analytics

Each evaluation rule maps to a small curated runbook in core.py. This supplies
a deterministic explanation without sending application data to an external model.
The API also returns an aggregate directed stage graph: nodes are funnel stages,
edges represent count totals reaching the next stage. This graph is not a graph
database, individual journey reconstruction, or semantic GraphRAG.

A future RAG extension could retrieve approved internal runbooks using embeddings
and attach source document identifiers and citations to recommendations.
A future GraphRAG extension could link coarse platform/workflow categories to
approved knowledge entities and aggregate outcome metrics. Evaluate retrieval
quality, provenance, freshness and privacy before introducing any model calls.
Neither vector retrieval nor semantic GraphRAG is implemented in this version.

## API and operational boundaries

| Endpoint | Response |
|---|---|
| GET / | Dashboard HTML |
| GET /health | Process availability |
| GET /api/report?start=YYYY-MM-DD&end=YYYY-MM-DD&platform=Gemini | Aggregate JSON |
| GET /static/... | Static frontend resources |

Report ranges are bounded to 366 days. Platform filters are allowlisted.
The API has no ingestion, administrative write or external-target endpoints.
If ANALYTICS_TOKEN is configured, requests require an exact Bearer token.
A browser dashboard in an authenticated deployment requires a trusted reverse
proxy that authenticates the operator and injects the server-side token.
Do not publish the default tokenless service on a public interface. TLS,
organizational SSO, per-user authorization and access auditing belong at the
deployment boundary. The health route only confirms process availability; it is
not a database health check.

Container development:

```bash
docker build -t agent-analytics .
docker run --rm -p 127.0.0.1:8080:8080 -v agent-analytics-data:/app/data agent-analytics
```

Use a persistent volume and run the operator CLI against the same database,
with appropriate ownership. To seed a fresh container volume before serving:

```bash
docker run --rm -v agent-analytics-data:/app/data agent-analytics python -m agent_analytics --db /app/data/analytics.sqlite demo
```

Container and external identity proxy deployments were not exercised in the
initial environment. Prefer a dedicated internal hostname; rotate credentials
and never commit a service token. Back up using SQLite's consistent backup
mechanism and test restore. Provision storage encryption and retention controls.
Only input trusted aggregate files. The review rationale is local operator text;
do not include personal identifiers or secrets. Public export of review rationale
is intentionally omitted from the report API.

## Scalability roadmap

The original running architecture intentionally favors correctness and inspectability.
For a multi-tenant enterprise deployment, introduce separate tenant identities,
authorization, retention and isolation before sharing data between customers.
Use an authenticated upstream collector, durable event streaming (Kafka), batch
aggregation with Flink or SQL, partitioned OLAP storage (BigQuery or ClickHouse),
materialized daily rollups, and a dedicated reporting API. Define late-arriving
data and snapshot versions before enabling distributed writers. Keep public
exports subject to privacy review. Use OpenTelemetry for the service's own
operational metrics. See the enterprise integration edition below for optional adapters and deployment templates. Integrated GA4 data transfer is still a roadmap item.

## Testing and readiness

The initial automated suite tests atomic validation, idempotent replacement,
cohort schema restrictions, funnel consistency, weighted aggregation,
filters, invalid ranges, non-mutating review decisions, HTTP and token checks.
GitHub Actions runs the suite on pushes and pull requests. Browser verification
is provided separately. No external traffic is collected, and no third-party
service is required to run the core demo.

This is a runnable initial reference implementation, not an independently audited
production deployment. Before real use, validate upstream measurement semantics,
access controls, retention, dependency updates, load, recovery, concurrency and
privacy. Explicitly approve the release against your organization's requirements.

# Enterprise integration edition (0.2)

The enterprise service is additive: the original SQLite demo and dashboard remain
available. This edition provides a tenant-authorized reporting API, React/TypeScript
client, deterministic knowledge retrieval and forecast, optional exchange adapters
for the requested distributed services, and deployment templates. The local test
suite now covers both editions. It has not been deployed to live external services.

```mermaid
flowchart LR
  A[Approved tenant aggregate files] --> B[Schema validation]
  B --> C[SQLite tenant snapshot]
  B --> D[Explicit exchange CLI]
  D --> E[Kafka revisions]
  E --> F[Flink latest-cohort materialization]
  F --> G[Kafka upsert topic]
  D --> H[ClickHouse revision table]
  D --> I[BigQuery revision table]
  D --> J[OTel aggregate import counters]
  K[SSO issuer and explicit ACL] --> L[Enterprise reporting API]
  C --> L
  L --> M[React dashboard]
  L --> N[PostgreSQL audit or SQLite audit]
  L --> O[Redis deterministic forecast cache]
  L --> P[Runbook retrieval and knowledge graph]
  P --> Q[Human-reviewed recommendations]
  J --> R[Prometheus / Grafana]
```

The distributed export pipelines are **explicit parallel paths**: the enterprise
reporting API still uses the per-tenant SQLite snapshot as its authoritative read
model. Flink materializes an upsert Kafka topic; it does not automatically push to
ClickHouse or BigQuery. An operator may exchange the same validated snapshots
through the provided adapters. No raw traffic, external target discovery, or
arbitrary tool execution is part of this platform.

## Implementation and verification matrix

| Technology | Implemented artifact | Verification status |
|---|---|---|
| OpenTelemetry | Explicit aggregate-import metric exporter; OTLP collector metrics pipeline | External SDK/service not available locally |
| Kafka | Validated revision publisher with acknowledgement and flush | Producer calls unit-tested with mocks |
| Flink | Kafka source, validated latest-per-cohort SQL, upsert sink | SQL template; not executed against Flink |
| ClickHouse | Revision schema, latest view, insert adapter | Adapter calls unit-tested with mocks |
| BigQuery | Partitioned table/view and batch append adapter | Requires tenant dataset and ADC; not live-tested |
| PostgreSQL | Append audit schema and parameterized write adapter | Local SQLite audit path tested, PostgreSQL not live-tested |
| Redis | Tenant+snapshot digest forecast cache with short TTL | Fallback unit-tested with mock |
| LangGraph | Aggregate grounding and review gate graph | Optional dependency; not runtime-tested |
| Google ADK | Read-only no-tool advisor agent factory | Optional dependency; not runtime-tested |
| RAG / GraphRAG | Local lexical vector retrieval, one-hop curated document graph context | Retrieval and graph tests pass; no embedding LLM or graph database |
| Gemini | Explicit curated-evidence summarization adapter | Requires configured SDK client; not live-tested |
| MCP | Operator-bound read-only stdio report server | Optional SDK; not runtime-tested |
| A2A | Limited synchronous 0.3 JSON-RPC message/send endpoint | Request, error and tenant checks tested; not full protocol |
| React / TypeScript | Original enterprise dashboard with filter and CSV action | Build CI provided; local npm dependency cache unavailable, not built |
| Kubernetes / Helm / Terraform | Internal single-replica service, persistent volume, mounted ACL, Terraform Helm release | Templates not cluster-tested |
| Prometheus / Grafana | Process counters, metrics endpoint, scrape/dashboard templates | Endpoint tested; live monitoring not exercised |
| SSO / RBAC / Audit | Offline-configured RSA issuer keys, issuer/audience/expiry checks, explicit per-subject tenant ACL | JWT and cross-tenant access tests pass |

## Enterprise quick start

Install the optional dependencies in a separate virtual environment using
`pip install -r requirements-enterprise.txt`. For the local reporting runtime
alone, install the base requirements plus `PyJWT[crypto]` and `httpx`.

Provision one directory per tenant with a dedicated SQLite database. The demo
example is synthetic:

```bash
python -m agent_analytics --db data/tenants/demo/analytics.sqlite demo
```

Create an access configuration file mounted outside version control. Populate
issuer and audience from your identity provider; copy the current public RSA JWKS
from that provider through an approved operational process. Use stable subject
identifiers and assign explicit roles. Example structure (replace example fields):

```json
{
  "issuer": "https://identity.example",
  "audience": "agent-analytics",
  "jwks": {"keys": []},
  "principals": {
    "operator-subject": {"demo": "analyst"},
    "monitoring-subject": {"ops": "admin"}
  }
}
```

An empty key list is intentionally invalid. Production keys must come from the
trusted issuer, not from the caller. Restart the service after rotating this
configuration; this adapter does not perform dynamic discovery or interactive
OIDC login. Access tokens must have RS256 signatures and valid issuer, audience,
expiry, issued-at and subject. Configure the IdP to issue appropriately scoped
access tokens for this audience, and manage TLS and token lifecycle at the
proxy. The browser accepts an access token in memory only; it does not persist
tokens or implement an OAuth redirect/token refresh flow.

```bash
export ANALYTICS_ACCESS_CONFIG=/path/to/access.json
export ANALYTICS_TENANTS=data/tenants
cd frontend && npm install && npm run build && cd ..
uvicorn agent_analytics.enterprise.api:from_environment --factory --host 127.0.0.1 --port 8080
```

The React client is served from frontend/dist if built. Optionally configure
ANALYTICS_REDIS_URL for short TTL forecast caching and ANALYTICS_POSTGRES_DSN for
audit writes after applying infra/sql/postgres.sql. The default audit is local
SQLite. Audit storage failures fail closed for protected API operations. Do not
share a writable tenant directory with untrusted users or processes; database
provisioning is an operator-only action. Store credentials in deployment secrets,
not environment files committed to Git.

### APIs and access

| API | Role | Purpose |
|---|---|---|
| GET /api/v2/{tenant}/report | viewer, analyst, admin | Aggregate activity, cost, recommendations, forecast |
| GET /api/v2/{tenant}/export.csv | analyst, admin | Daily rollup CSV download |
| POST /api/v2/{tenant}/a2a | viewer, analyst, admin | Literal report request using synchronous JSON-RPC subset |
| GET /metrics | ops tenant admin | Low-cardinality process counters |
| GET /health | platform health monitor | Liveness only |

Each tenant request requires a valid bearer token and independent ACL lookup.
Role assignments are local configuration, not self-asserted JWT role claims.
The report API never accepts database paths, credentials, SQL or a target URL.
Successful authorized requests are logged with tenant, role, action, UTC epoch
and a hashed principal identifier. This audit is not tamper-evident and denied
requests are represented only by an aggregate process counter. Add centralized,
restricted, retention-managed audit storage for compliance. Roles cover reads
and exports; data ingestion and review remain explicit local operator actions.

### Distributed snapshot exchange

Use a separate topic, ClickHouse database, BigQuery dataset and service identity
for each tenant. Apply the SQL schema in infra/sql to provision the destination.
The revision field is an operator-controlled, monotonically increasing numeric
snapshot version; equal revision numbers must always carry identical data.
These adapters provide at-least-once publication semantics, not a cross-system
distributed transaction. On Kafka acknowledgement uncertainty, retry the same
revision and payload. Never treat revision exports as incremental counters.

```bash
# ANALYTICS_KAFKA_CONFIG points to a private producer configuration JSON.
# ANALYTICS_KAFKA_TOPIC names a tenant-specific aggregate topic.
python -m agent_analytics.enterprise.exchange kafka aggregates.json --revision 3

# ANALYTICS_CLICKHOUSE_CONFIG points to a private client configuration JSON.
python -m agent_analytics.enterprise.exchange clickhouse aggregates.json --revision 3

# ANALYTICS_BIGQUERY_TABLE points to the explicit tenant revision table.
python -m agent_analytics.enterprise.exchange bigquery aggregates.json --revision 3

# Configure OTLP exporter endpoint and transport credentials privately.
python -m agent_analytics.enterprise.exchange otel aggregates.json
```

Flink SQL illustrates latest-revision materialization using an upsert Kafka
sink. Apply on a managed Flink installation with the matching Kafka connector,
checkpointing, durable state, authenticated TLS broker properties, bounded
retention and dead-letter handling provisioned by infrastructure operators.
The sample broker hostname is a placeholder for private infrastructure.
ClickHouse and BigQuery latest views remove revision duplicates at query time;
they do not reject conflicting payloads with identical revision. The OLAP
tables are aggregate-only and their latest views must be used for reporting.

### Knowledge and agent topology

The RAG module uses a local term-frequency cosine index on five curated
documents. Its graph extension follows explicit document relationships and
adds one-hop related guidance with source identifiers. This is a small
deterministic retrieval + graph grounding baseline, not semantic GraphRAG over
a live knowledge graph. The API associates findings with these documents.
The baseline forecast estimates seven future dates from seven consecutive
observations; it refuses incomplete windows and provides no confidence interval.

The optional LangGraph adapter grounds aggregate findings and marks the need for
human review. Google ADK constructs an advisor without tools. Gemini invocation
is a separate explicit function accepting an operator-configured client and model,
and sends only the approved evidence fields. It never runs by default.
Model output is a recommendation and must not be interpreted as policy or
automatically applied. Evaluate retrieval accuracy and recommendation faithfulness
before using any external model.

MCP is a stdio server started by an authorized local host with ANALYTICS_DB set
to one tenant database. It has only a bounded read-only aggregate report tool.
A2A supports one synchronous message/send method accepting the literal text
report and returning a message with aggregate evidence. It is intentionally
a limited protocol subset; Agent Card discovery, task lifecycle, streaming,
notifications and interoperability certification are absent.

### Frontend and reporting

The new responsive React dashboard exposes the authorized report, platform and
date filters, journey funnel, workflow completion, usage/reliability table,
forecast and source-linked recommendations. Analysts and admins can export CSV.
The original static dashboard and its screenshot script remain for demo mode.
Local React dependency installation failed because the npm cache did not contain the required packages. Chromium is not installed in the local executor, so no real screenshots are
claimed. Capture the running demo in a browser before publishing screenshots.

### Deployment, monitoring and readiness

Dockerfile.enterprise builds the React UI and Python service into a non-root
container image. The Helm chart expects a pre-created namespace, Kubernetes
Secret containing access.json, image release and persistent volume claim.
Terraform installs that Helm chart using the operator's existing Kubernetes
context. It does not create cloud accounts, managed data warehouses, Kafka
clusters, public ingress or identity providers. Set up TLS/private network
policy and workload identity explicitly. The single replica preserves SQLite
ownership; a horizontally scaled read path requires migration to an
authoritative shared data store. Readiness checks only process liveness and
must be strengthened when adding external dependencies.

The Prometheus and Grafana templates visualize successful report rate and
aggregate authorization-denial rate. The metrics scrape uses a separately
provisioned, rotating ops token. The OTLP collector receives application
aggregate counters only through private authenticated infrastructure. Set
alert SLOs and retention appropriate to the organization. Never use dynamic
tenant or principal labels in process metrics.

Before deploying: lock and scan dependencies; build and test the UI in CI;
validate Flink/SQL/SDK versions; exercise all external integrations in a
sandbox; test issuer key rotation, backups and restoration; run load and
failure testing; review data suppression and retention; obtain security and
privacy approval. The enterprise architecture is an implemented reference
with optional adapters, not an audited, fully live production platform.

## Dashboard report gallery

The images below are **static report exports**, generated from the project's deterministic synthetic-data report calculations. They are not browser screenshots and do not contain real user data.

### Overview — task outcomes, acquisition and conversion funnel

![Synthetic dashboard overview](docs/report-previews/overview.png)

### Resource usage — calls, errors, latency, tokens and cost

![Synthetic resource usage report](docs/report-previews/resources.png)

### Evaluation insights — recommendations and forecast

![Synthetic evaluation insights report](docs/report-previews/insights.png)

See [reproduction instructions](docs/report-previews/README.md). The [Capture dashboard screenshots workflow](.github/workflows/dashboard-screenshots.yml) installs Chromium on a GitHub runner, generates synthetic data, captures the running dashboard, and commits the three actual browser captures when successful. The static previews are independent of the workflow's outcome.

## Expanded report library — 28 analytical reports

The report catalog is generated directly from the selected, authorized aggregate
snapshot. The demo and enterprise dashboard both show category filtering, charts
and data tables; analysts and administrators can also download each report as CSV.
No raw request or personal identifier collection is required.

| Category | Reports | Demo-data report gallery |
|---|---:|---|
| Acquisition | 4 | [Preview](docs/report-library/acquisition.png) |
| Outcomes and conversion | 7 | [Preview](docs/report-library/outcomes.png) |
| Operations and reliability | 5 | [Preview](docs/report-library/operations.png) |
| Cost and resource economics | 5 | [Preview](docs/report-library/economics.png) |
| Daily and seven-day trends | 5 | [Preview](docs/report-library/trends.png) |
| Data quality | 2 | [Preview](docs/report-library/data-quality.png) |

### Report definitions and visuals

![Acquisition report library preview](docs/report-library/acquisition.png)

![Outcomes and conversion report library preview](docs/report-library/outcomes.png)

![Operations report library preview](docs/report-library/operations.png)

![Economics report library preview](docs/report-library/economics.png)

![Trends report library preview](docs/report-library/trends.png)

![Data quality report library preview](docs/report-library/data-quality.png)

These images are **static previews** generated from the actual synthetic-data
report catalog, not browser screenshots. The capture workflow has been updated
to include each of the six report categories when a browser-enabled runner
succeeds. See [report library reproducibility notes](docs/report-library/README.md).

### API, calculation semantics and access

- The demo /api/report and tenant-scoped /api/v2/{tenant}/report endpoints return
  a catalog array with stable report IDs, category, title, description, dimension,
  unit, kind and labeled numeric points.
- The enterprise GET /api/v2/{tenant}/reports/{report_id}.csv endpoint exports
  exactly the selected report with the same date/platform filters; viewer access
  is denied, and analyst or admin authorization is required.
- Totals reconcile across reported categories. Rates are calculated from summed
  numerators and denominators; undefined rates are null rather than zero.
- Daily trends include observed UTC days; missing days are not imputed. Seven-day
  comparison requires fourteen consecutive observed dates ending at the selected
  end date. Coverage reports show day presence, not proof of source completeness.
- The report catalog is intentionally coarse aggregate analytics; no inferred
  identities, raw traffic inspection, autonomous actions or individual journeys.

The expanded local test suite has 24 passing tests, including report count,
aggregation reconciliation, filtering, missing-data semantics, window comparison,
and tenant/role-restricted export. The static dashboard JavaScript passed syntax
checking; the React build and browser screenshots require their dependencies and
have not been verified in the local executor.

## Individual analytics report images

[Browse the full gallery of 28 individual report images](docs/report-library/individual/README.md).

Every existing report now has its own 1280 × 720 PNG, with labeled values and
a chart generated from the same synthetic-data catalog used by the product.
The nine previously committed overview/category previews are retained separately
(37 report images in total). These are generated report previews, not browser screenshots.

Reproduce the individual gallery with `PYTHONPATH=. python scripts/render_individual_reports.py`
after installing Pillow and the base dependencies.
