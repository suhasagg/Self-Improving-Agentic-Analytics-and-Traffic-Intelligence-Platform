import tempfile,unittest
from datetime import date,timedelta
from pathlib import Path
from fastapi.testclient import TestClient
from agent_analytics.core import demo_rows,import_rows,report
from agent_analytics.report_catalog import build_catalog,CATEGORIES
from agent_analytics.web import create_app

class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.root=tempfile.TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.path=Path(self.root.name)/"demo.sqlite"
        self.end=date(2026,12,17)
        self.start=self.end-timedelta(days=29)
        import_rows(self.path,demo_rows(self.end,30))
        self.data=report(self.path,self.start,self.end)
        self.catalog={r["id"]:r for r in build_catalog(self.data)}
    def test_report_count_and_unique_ids(self):
        self.assertEqual(len(self.catalog),28)
        self.assertEqual({r["category"] for r in self.catalog.values()},set(CATEGORIES))
    def test_reconciled_volume_and_cost(self):
        def values(key):return [p["value"] for p in self.catalog[key]["points"]]
        self.assertEqual(sum(values("platform-volume")),self.data["totals"]["started"])
        self.assertEqual(sum(values("workflow-volume")),self.data["totals"]["started"])
        self.assertAlmostEqual(sum(values("platform-share")),100,places=4)
        self.assertAlmostEqual(sum(values("platform-cost")),self.data["totals"]["cost_usd"],places=4)
        self.assertEqual(sum(values("stage-dropoff")),self.data["totals"]["started"]-self.data["totals"]["converted"])
    def test_filter_and_zero_denominators(self):
        only=report(self.path,self.start,self.end,"Gemini")
        c={r["id"]:r for r in build_catalog(only)}
        self.assertEqual(c["platform-share"]["points"],[{"label":"Gemini","value":100.0}])
        empty=report(self.path,date(2020,1,1),date(2020,1,3))
        c={r["id"]:r for r in build_catalog(empty)}
        self.assertTrue(all(p["value"] is None for p in c["stage-progression"]["points"]))
        self.assertEqual(c["observed-day-coverage"]["points"],[{"label":"Observed","value":0},{"label":"Missing","value":3}])
        self.assertEqual(c["week-comparison"]["points"],[])
    def test_window_comparison(self):
        points=self.catalog["week-comparison"]["points"]
        self.assertEqual(len(points),2)
        self.assertEqual(points[1]["value"],sum(r["started"] for r in self.data["days"][-7:]))
        self.assertEqual(points[0]["value"],sum(r["started"] for r in self.data["days"][-14:-7]))
    def test_demo_api_returns_catalog(self):
        client=TestClient(create_app(self.path,token=""))
        r=client.get("/api/report",params={"start":str(self.start),"end":str(self.end)})
        self.assertEqual(r.status_code,200)
        self.assertEqual(len(r.json()["catalog"]),28)

