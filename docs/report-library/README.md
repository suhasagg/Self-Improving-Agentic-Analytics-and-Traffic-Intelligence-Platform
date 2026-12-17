# Expanded report library

The product now returns 28 report definitions from the authorized aggregate
snapshot. Both dashboards expose a category selector, individual visualizations
and readable data tables. The authenticated enterprise API additionally provides
a separate CSV endpoint for each report, restricted to analyst/admin roles.

| Category | Reports | Preview |
|---|---:|---|
| Acquisition | 4 | [acquisition.png](acquisition.png) |
| Outcomes | 7 | [outcomes.png](outcomes.png) |
| Operations | 5 | [operations.png](operations.png) |
| Economics | 5 | [economics.png](economics.png) |
| Trends | 5 | [trends.png](trends.png) |
| Data quality | 2 | [data-quality.png](data-quality.png) |

These PNGs are reproducible, static **report previews**, not actual screenshots
of the browser UI. Every value comes from the report catalog and the deterministic
synthetic dataset (November 18–December 17, 2026). They do not contain real user
data. Bars are scaled within each report; percent comparison bars have a
0–100% scale. In the real UI, select a data table to check the exact values.

Reproduce:
```bash
pip install pillow
PYTHONPATH=. python scripts/render_catalog_previews.py
```

Actual browser capture is included in scripts/capture_dashboard.py and the
Capture dashboard screenshots workflow. The workflow requires a functional
runner with Chromium, installed dependencies, and permission to commit image
files. The previous environment had no Chromium executable, and its workflow
run failed without accessible logs; these previews do not represent a successful
browser capture.
