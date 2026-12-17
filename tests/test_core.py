import tempfile
import unittest
from pathlib import Path
from datetime import date
from pydantic import ValidationError
from fastapi.testclient import TestClient
from agent_analytics.core import import_rows, demo_rows, report, recommendations, save_review, reviews
from agent_analytics.web import create_app

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db=Path(self.temp.name)/"test.sqlite"
        self.day=date(2026,12,17)
        self.rows=demo_rows(self.day,1)

    def test_replay_and_weighted_metrics(self):
        import_rows(self.db,self.rows)
        import_rows(self.db,self.rows)
        t=report(self.db,self.day,self.day)["totals"]
        self.assertEqual(t["started"],sum(r["started"] for r in self.rows))
        self.assertEqual(t["completion_pct"],round(100*t["completed"]/t["started"],2))

    def test_atomic_validation(self):
        self.rows[1]["started"]=1
        with self.assertRaises(ValidationError):
            import_rows(self.db,self.rows)
        self.assertEqual(report(self.db,self.day,self.day)["totals"]["started"],0)

    def test_privacy_schema(self):
        self.rows[0]["user_id"]="not permitted"
        with self.assertRaises(ValidationError):
            import_rows(self.db,self.rows)

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            import_rows(self.db,[self.rows[0],self.rows[0]])

    def test_bad_funnel(self):
        self.rows[0]["completed"]=self.rows[0]["started"]+1
        with self.assertRaises(ValidationError):
            import_rows(self.db,self.rows)

    def test_platform_filter(self):
        import_rows(self.db,self.rows)
        r=report(self.db,self.day,self.day,"Gemini")
        self.assertEqual(len(r["platforms"]),1)
        self.assertEqual(r["platforms"][0]["platform"],"Gemini")

    def test_invalid_range(self):
        with self.assertRaises(ValueError):
            report(self.db,self.day,date(2020,1,1))

    def test_review_and_no_side_effect(self):
        import_rows(self.db,self.rows)
        result=report(self.db,self.day,self.day)
        rec=recommendations(result)[0]
        save_review(self.db,rec,"approved","Checked aggregate evaluation.")
        self.assertEqual(reviews(self.db)[0]["decision"],"approved")
        self.assertEqual(report(self.db,self.day,self.day),result)

    def test_api(self):
        import_rows(self.db,self.rows)
        client=TestClient(create_app(self.db,token=""))
        response=client.get("/api/report",params={"start":str(self.day),"end":str(self.day)})
        self.assertEqual(response.status_code,200)
        self.assertGreater(response.json()["totals"]["started"],0)
        self.assertEqual(response.headers["cache-control"],"no-store")
        self.assertEqual(client.get("/api/report?platform=unknown").status_code,400)
        self.assertEqual(client.get("/").status_code,200)

    def test_token(self):
        client=TestClient(create_app(self.db,token="example-test-secret"))
        self.assertEqual(client.get("/health").status_code,401)
        self.assertEqual(client.get("/health",headers={"Authorization":"Bearer example-test-secret"}).status_code,200)

if __name__=="__main__":
    unittest.main()
