# Individual report gallery

One PNG per report, generated from synthetic aggregate data. These are static previews, not browser screenshots.

Report period: 2026-11-18 to 2026-12-17. Total: 28 images.

## Acquisition

### Task starts by platform

Application-reported platform categories.

![Task starts by platform](platform-volume.png)

### Platform share

Platform starts divided by all selected starts.

![Platform share](platform-share.png)

### Task starts by workflow

Volume by approved workflow category.

![Task starts by workflow](workflow-volume.png)

### Workflow mix

Share of selected task starts.

![Workflow mix](workflow-share.png)

## Outcomes

### Journey stage totals

Coarse count of tasks reaching each reported stage.

![Journey stage totals](funnel.png)

### Stage drop-off

Previous stage minus next stage; not a reconstructed user journey.

![Stage drop-off](stage-dropoff.png)

### Stage progression

Tasks reaching next stage / preceding stage.

![Stage progression](stage-progression.png)

### Completion by platform

Completed tasks / starts.

![Completion by platform](platform-completion.png)

### Completion by workflow

Completed tasks / starts.

![Completion by workflow](workflow-completion.png)

### Conversion by platform

Converted tasks / starts.

![Conversion by platform](platform-conversion.png)

### Conversion by workflow

Converted tasks / starts.

![Conversion by workflow](workflow-conversion.png)

## Operations

### Tool calls by platform

Total reported tool invocations.

![Tool calls by platform](platform-calls.png)

### Failed calls by platform

Reported failed calls, not security incidents.

![Failed calls by platform](platform-errors.png)

### Call error rate by platform

Failed calls / total calls.

![Call error rate by platform](platform-error-rate.png)

### Mean call duration by platform

Total call duration / calls; not a latency percentile.

![Mean call duration by platform](platform-latency.png)

### Calls per started task

Calls / started tasks by workflow.

![Calls per started task](workflow-call-intensity.png)

## Economics

### Tokens by platform

Reported total input plus output tokens.

![Tokens by platform](platform-tokens.png)

### Reported cost by platform

Reported aggregate costs in USD.

![Reported cost by platform](platform-cost.png)

### Cost allocation by workflow

Workflow reported cost / selected total cost.

![Cost allocation by workflow](workflow-cost-share.png)

### Cost per completed task

Reported USD cost / completed tasks by workflow.

![Cost per completed task](cost-per-completion.png)

### Tokens per tool call

Reported tokens / calls by platform.

![Tokens per tool call](tokens-per-call.png)

## Trends

### Daily task starts

UTC observed day totals; absent days remain unavailable.

![Daily task starts](daily-starts.png)

### Daily completion rate

Completed / started for observed UTC days.

![Daily completion rate](daily-completion.png)

### Daily reported cost

Observed UTC day cost; no missing-day imputation.

![Daily reported cost](daily-cost.png)

### Daily call error rate

Failed calls / calls for observed UTC days.

![Daily call error rate](daily-error-rate.png)

### Seven-day activity comparison

Two complete adjacent seven-day windows required; no imputation.

![Seven-day activity comparison](week-comparison.png)

## Data quality

### Observed-day coverage

Day presence only; not completeness of each source or cohort.

![Observed-day coverage](observed-day-coverage.png)

### Reported category coverage

Number of distinct reported categories, not unique agents or identities.

![Reported category coverage](category-coverage.png)

## Reproduce

Run from the repository root: `PYTHONPATH=. python scripts/render_individual_reports.py`. Requires Pillow and the base Python dependencies.
