# Dashboard report previews

These PNGs are static report exports drawn from the same synthetic demo data,
report calculation, forecasting and evaluation functions as the application.
They are not browser captures of the React or HTML dashboard. No live user or
third-party data is included.

- overview.png: task volume, completion and conversion, platform mix, journey funnel.
- resources.png: per-platform calls, error rate, mean latency, tokens and cost.
- insights.png: evaluation recommendations and the seven-day baseline forecast.

Reproduce with `pip install pillow`, the base dependencies, and
`PYTHONPATH=. python scripts/render_report_previews.py`.

For actual browser screenshots, run the existing capture script against the
demo server with Playwright Chromium, or execute the Capture dashboard
screenshots workflow. The workflow uses synthetic data, writes only the three
fixed screenshot paths, and pushes without force. It can fail if repository
branch protection or Actions contents permissions prevent the commit.
