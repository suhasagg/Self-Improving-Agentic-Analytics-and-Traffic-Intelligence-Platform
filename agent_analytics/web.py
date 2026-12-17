"""Read-only dashboard. Bind to loopback; use an authenticated proxy in deployments."""
import os
import hmac
from datetime import date, timedelta
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from .core import report, recommendations, reviews
from .report_catalog import build_catalog

STATIC = Path(__file__).parent/"static"
def create_app(db_path: Path | None=None, token: str | None=None):
    path = db_path or Path(os.getenv("ANALYTICS_DB","data/analytics.sqlite"))
    access_token = token if token is not None else os.getenv("ANALYTICS_TOKEN")
    app=FastAPI(title="Agent Analytics", docs_url=None, redoc_url=None, openapi_url=None)
    @app.middleware("http")
    async def boundary(request: Request, call_next):
        if access_token:
            auth=request.headers.get("authorization","")
            if not hmac.compare_digest(auth.encode(), ("Bearer "+access_token).encode()):
                return JSONResponse({"detail":"unauthorized"},status_code=401,headers={"WWW-Authenticate":"Bearer"})
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        return response
    @app.get("/")
    def home():
        return FileResponse(STATIC/"index.html")
    @app.get("/health")
    def health():
        return {"status":"ok"}
    @app.get("/api/report")
    def get_report(start: date | None=None, end: date | None=None, platform: str | None=None):
        end=end or date.today()
        start=start or end-timedelta(days=29)
        try:
            result=report(path,start,end,platform)
        except ValueError as exc:
            raise HTTPException(400,str(exc)) from exc
        result["recommendations"]=recommendations(result)
        result["reviews"]=reviews(path)
        result["catalog"]=build_catalog(result)
        return result
    app.mount("/static",StaticFiles(directory=STATIC),name="static")
    return app

app=create_app()
