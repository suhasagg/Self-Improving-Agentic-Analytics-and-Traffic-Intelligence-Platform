"""Tenant-scoped, JWT-authenticated aggregate reporting service."""
from datetime import date,timedelta
from pathlib import Path
import csv,io,json,os
from collections import Counter
from threading import Lock
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from ..core import report,recommendations
from ..report_catalog import build_catalog
from .governance import Access,Audit
from .knowledge import forecast,graph_retrieve
from .integrations import forecast_cached
from .a2a import respond

def create_app(access:Access, root:Path, audit:Audit, redis_client=None):
    app=FastAPI(title="Tenant analytics",docs_url=None,redoc_url=None,openapi_url=None)
    metrics=Counter();lock=Lock()
    @app.middleware("http")
    async def headers(req,call_next):
        response=await call_next(req)
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Content-Security-Policy"]="default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
        return response
    def authorize(req,tenant,action,roles={"viewer","analyst","admin"}):
        try: identity=access.authorize(req.headers.get("authorization",""),tenant,roles)
        except PermissionError:
            with lock:metrics["denied"]+=1
            raise HTTPException(403,"access denied")
        audit.record(identity,action)
        return identity
    def get_snapshot(tenant,start,end,platform):
        end=end or date.today();start=start or end-timedelta(days=29)
        path=root/tenant/"analytics.sqlite"
        if not path.is_file():raise HTTPException(404,"tenant data unavailable")
        try:return report(path,start,end,platform)
        except ValueError as e:raise HTTPException(400,str(e))
    @app.get("/health")
    def health():return {"status":"ok"}
    @app.get("/metrics")
    def metric(req:Request):
        authorize(req,"ops","metrics",{"admin"})
        with lock:
            return PlainTextResponse("# TYPE agent_analytics_requests_total counter\n"+
                    "\n".join(f'agent_analytics_requests_total{{outcome="{k}"}} {metrics[k]}' for k in ("report","export","denied"))+"\n")
    @app.get("/api/v2/{tenant}/report")
    def tenant_report(tenant:str,req:Request,start:date|None=None,end:date|None=None,platform:str|None=None):
        authorize(req,tenant,"report")
        data=get_snapshot(tenant,start,end,platform)
        proposals=recommendations(data)
        for item in proposals:item["sources"]=graph_retrieve(item["rule"])
        prediction=forecast_cached(redis_client,tenant,data) if redis_client else forecast(data)
        with lock:metrics["report"]+=1
        return {**data,"recommendations":proposals,"forecast":prediction,"catalog":build_catalog(data)}
    @app.get("/api/v2/{tenant}/export.csv")
    def export(tenant:str,req:Request,start:date|None=None,end:date|None=None,platform:str|None=None):
        authorize(req,tenant,"export",{"analyst","admin"})
        data=get_snapshot(tenant,start,end,platform)
        out=io.StringIO();fields=["day","started","invoked","completed","converted","calls","errors","tokens","cost_usd"]
        writer=csv.DictWriter(out,fieldnames=fields,extrasaction="ignore");writer.writeheader();writer.writerows(data["days"])
        with lock:metrics["export"]+=1
        return Response(out.getvalue(),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=aggregate-report.csv"})
    @app.get("/api/v2/{tenant}/reports/{report_id}.csv")
    def export_catalog_report(tenant:str,report_id:str,req:Request,start:date|None=None,end:date|None=None,platform:str|None=None):
        authorize(req,tenant,"export-report",{"analyst","admin"})
        data=get_snapshot(tenant,start,end,platform)
        item=next((r for r in build_catalog(data) if r["id"]==report_id),None)
        if item is None:raise HTTPException(404,"unknown report")
        out=io.StringIO()
        writer=csv.writer(out)
        writer.writerow([item["dimension"],"value","unit"])
        writer.writerows((p["label"],p["value"],item["unit"]) for p in item["points"])
        with lock:metrics["export"]+=1
        return Response(out.getvalue(),media_type="text/csv",
                        headers={"Content-Disposition":"attachment; filename="+item["id"]+".csv"})
    @app.post("/api/v2/{tenant}/a2a")
    async def a2a(tenant:str,req:Request):
        authorize(req,tenant,"a2a-report")
        # Read one bounded JSON-RPC message; never dispatch tools or external targets.
        body=bytearray()
        async for chunk in req.stream():
            body.extend(chunk)
            if len(body)>8192:raise HTTPException(413,"request too large")
        try: payload=json.loads(body)
        except ValueError:raise HTTPException(400,"invalid JSON")
        return respond(payload,lambda:get_snapshot(tenant,None,None,None))
    dashboard=Path(os.environ.get("ANALYTICS_FRONTEND","frontend/dist"))
    if dashboard.is_dir():app.mount("/",StaticFiles(directory=dashboard,html=True),name="dashboard")
    return app

def from_environment():
    config=json.loads(Path(os.environ["ANALYTICS_ACCESS_CONFIG"]).read_text())
    root=Path(os.environ.get("ANALYTICS_TENANTS","data/tenants"))
    cache=None
    if os.getenv("ANALYTICS_REDIS_URL"):
        import redis
        cache=redis.Redis.from_url(os.environ["ANALYTICS_REDIS_URL"],socket_timeout=2,socket_connect_timeout=2)
    return create_app(Access(config),root,Audit(root/"audit.sqlite",os.getenv("ANALYTICS_POSTGRES_DSN")),cache)
