import json,tempfile,time,unittest
from pathlib import Path
from datetime import date,timedelta
from unittest.mock import Mock
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm
from fastapi.testclient import TestClient
from agent_analytics.core import demo_rows,import_rows,report
from agent_analytics.enterprise.api import create_app
from agent_analytics.enterprise.governance import Access,Audit
from agent_analytics.enterprise.knowledge import retrieve,graph_retrieve,forecast
from agent_analytics.enterprise.integrations import publish_kafka,export_clickhouse,forecast_cached
from agent_analytics.enterprise.agents import evidence

class EnterpriseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        key=json.loads(RSAAlgorithm.to_jwk(cls.private.public_key()));key["kid"]="test"
        cls.access=Access({"issuer":"https://identity.example","audience":"analytics",
                          "jwks":{"keys":[key]},"principals":{"alice":{"a":"analyst"},"bob":{"b":"viewer"},"ops":{"ops":"admin"}}})
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.day=date.today()
        self.rows=demo_rows(self.day,10)
        import_rows(self.root/"a"/"analytics.sqlite",self.rows)
        import_rows(self.root/"b"/"analytics.sqlite",demo_rows(self.day,1))
        self.client=TestClient(create_app(self.access,self.root,Audit(self.root/"audit.sqlite")))
    def auth(self,subject="alice",aud="analytics",expires=300):
        now=int(time.time())
        token=jwt.encode({"sub":subject,"iss":"https://identity.example","aud":aud,"iat":now,"exp":now+expires},
                         self.private,algorithm="RS256",headers={"kid":"test"})
        return {"Authorization":"Bearer "+token}
    def test_tenant_isolation(self):
        self.assertEqual(self.client.get("/api/v2/a/report",headers=self.auth()).status_code,200)
        self.assertEqual(self.client.get("/api/v2/b/report",headers=self.auth()).status_code,403)
        self.assertEqual(self.client.get("/api/v2/a/report").status_code,403)
    def test_roles_export_and_audit(self):
        self.assertEqual(self.client.get("/api/v2/b/export.csv",headers=self.auth("bob")).status_code,403)
        r=self.client.get("/api/v2/a/export.csv",headers=self.auth())
        self.assertEqual(r.status_code,200);self.assertIn("day,started",r.text)
        import sqlite3
        with sqlite3.connect(self.root/"audit.sqlite") as db:
            self.assertEqual(db.execute("SELECT action FROM analytics_audit").fetchone()[0],"export")
    def test_bad_audience_and_expired(self):
        self.assertEqual(self.client.get("/api/v2/a/report",headers=self.auth(aud="wrong")).status_code,403)
        self.assertEqual(self.client.get("/api/v2/a/report",headers=self.auth(expires=-60)).status_code,403)
    def test_metrics(self):
        self.client.get("/api/v2/a/report",headers=self.auth())
        self.assertEqual(self.client.get("/metrics",headers=self.auth()).status_code,403)
        self.assertIn('outcome="report"} 1',self.client.get("/metrics",headers=self.auth("ops")).text)
    def test_graph_and_forecast(self):
        self.assertEqual(retrieve("completion")[0]["id"],"K01")
        self.assertTrue(any(x["relationship"]=="related" for x in graph_retrieve("completion")))
        d=report(self.root/"a"/"analytics.sqlite",self.day-timedelta(days=9),self.day)
        self.assertEqual(len(forecast(d)["points"]),7)
        self.assertNotIn("platforms",evidence(d))
    def test_cache_fallback(self):
        client=Mock();client.get.side_effect=RuntimeError("unavailable")
        d=report(self.root/"a"/"analytics.sqlite",self.day,self.day)
        self.assertEqual(forecast_cached(client,"a",d),forecast(d))
    def test_exchange_mocks(self):
        producer=Mock();producer.flush.return_value=0
        self.assertEqual(publish_kafka(producer,"tenant-topic",self.rows[:2],1),2)
        self.assertEqual(producer.produce.call_count,2)
        client=Mock();self.assertEqual(export_clickhouse(client,self.rows[:2],1),2)
        self.assertEqual(client.insert.call_args.args[0],"agent_daily")
        self.assertRaises(ValueError,publish_kafka,producer,"tenant-topic",self.rows[:2],0)
    def test_a2a(self):
        path="/api/v2/a/a2a";headers=self.auth()
        request={"jsonrpc":"2.0","id":"1","method":"message/send","params":{"message":{"role":"user","parts":[{"kind":"text","text":"report"}]}}}
        response=self.client.post(path,json=request,headers=headers)
        self.assertEqual(response.json()["result"]["role"],"agent")
        request["method"]="other"
        self.assertEqual(self.client.post(path,json=request,headers=headers).json()["error"]["code"],-32601)
        self.assertEqual(self.client.post("/api/v2/b/a2a",json=request,headers=headers).status_code,403)

    def test_catalog_export(self):
        r=self.client.get("/api/v2/a/reports/platform-volume.csv",headers=self.auth())
        self.assertEqual(r.status_code,200);self.assertIn("platform,value,unit",r.text)
        self.assertEqual(self.client.get("/api/v2/b/reports/platform-volume.csv",headers=self.auth("bob")).status_code,403)
        self.assertEqual(self.client.get("/api/v2/b/reports/platform-volume.csv",headers=self.auth()).status_code,403)
        self.assertEqual(self.client.get("/api/v2/a/reports/unknown.csv",headers=self.auth()).status_code,404)

if __name__=="__main__":unittest.main()
