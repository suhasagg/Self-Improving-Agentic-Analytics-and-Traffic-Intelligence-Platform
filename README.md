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

### Dashboard screenshots

Actual browser capture is reproducible using the
[dashboard screenshot instructions](docs/screenshots/README.md). The script
captures the overview, resource/insight section, and a platform-filtered report.
Chromium was missing in the initial execution environment, so no browser
screenshots are claimed or checked in. The dashboard itself is included.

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

The running architecture intentionally favors correctness and inspectability.
For a multi-tenant enterprise deployment, introduce separate tenant identities,
authorization, retention and isolation before sharing data between customers.
Use an authenticated upstream collector, durable event streaming (Kafka), batch
aggregation with Flink or SQL, partitioned OLAP storage (BigQuery or ClickHouse),
materialized daily rollups, and a dedicated reporting API. Define late-arriving
data and snapshot versions before enabling distributed writers. Keep public
exports subject to privacy review. Use OpenTelemetry for the service's own
operational metrics. Kubernetes, Terraform, integrated GA4 data transfer,
BigQuery, Kafka, MCP, A2A, and live Gemini are design extensions, not implemented
or validated integrations in this release.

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
