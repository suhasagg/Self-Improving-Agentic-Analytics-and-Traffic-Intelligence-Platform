# Dashboard captures

Run the synthetic demo server and then install Playwright and its browser:

    python -m pip install playwright
    python -m playwright install chromium
    python scripts/capture_dashboard.py

Expected files: overview.png, resources-and-insights.png, and platform-filter.png.
The screenshot runner also checks that the report has four KPI cards and six
platform rows and that selecting Gemini narrows the result to one row.

No screenshots are included in this initial commit: Chromium was unavailable in
the execution environment. Do not represent these captures as completed until
the runner succeeds. Use only synthetic data for public screenshots.
