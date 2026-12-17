"""Validated aggregate import, consistent reports, and governed recommendations."""
from __future__ import annotations

import json
import sqlite3
import re
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

PLATFORMS = ("Gemini", "ChatGPT", "Claude", "Copilot", "Enterprise", "Other")
WORKFLOWS = ("research", "support", "commerce", "productivity")
MIN_COHORT = 20
MAX_DAYS = 366
SCHEMA = """
CREATE TABLE IF NOT EXISTS daily (
 day TEXT NOT NULL, platform TEXT NOT NULL, workflow TEXT NOT NULL,
 started INTEGER NOT NULL, invoked INTEGER NOT NULL, completed INTEGER NOT NULL,
 converted INTEGER NOT NULL, calls INTEGER NOT NULL, errors INTEGER NOT NULL,
 duration_ms INTEGER NOT NULL, tokens INTEGER NOT NULL, cost_micros INTEGER NOT NULL,
 PRIMARY KEY(day,platform,workflow));
CREATE TABLE IF NOT EXISTS reviews (
 id TEXT PRIMARY KEY, rule TEXT NOT NULL, decision TEXT NOT NULL,
 rationale TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
"""
METRICS = ("started","invoked","completed","converted","calls","errors","duration_ms","tokens","cost_micros")

class DailyAggregate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    day: date
    platform: Literal["Gemini","ChatGPT","Claude","Copilot","Enterprise","Other"]
    workflow: Literal["research","support","commerce","productivity"]
    started: StrictInt = Field(ge=MIN_COHORT, le=10_000_000)
    invoked: StrictInt = Field(ge=0, le=10_000_000)
    completed: StrictInt = Field(ge=0, le=10_000_000)
    converted: StrictInt = Field(ge=0, le=10_000_000)
    calls: StrictInt = Field(ge=0, le=100_000_000)
    errors: StrictInt = Field(ge=0, le=100_000_000)
    duration_ms: StrictInt = Field(ge=0, le=10**13)
    tokens: StrictInt = Field(ge=0, le=10**13)
    cost_micros: StrictInt = Field(ge=0, le=10**13)

    @model_validator(mode="after")
    def consistency(self):
        if not self.started >= self.invoked >= self.completed >= self.converted:
            raise ValueError("funnel must be monotone")
        if self.errors > self.calls or self.invoked > self.calls:
            raise ValueError("invalid call counters")
        if not self.calls and (self.duration_ms or self.tokens or self.cost_micros):
            raise ValueError("resource totals require calls")
        return self

@contextmanager
def connection(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA busy_timeout=15000")
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        with db:
            yield db
    finally:
        db.close()

def import_rows(path: Path, records: list[object]) -> int:
    if not isinstance(records, list) or not 1 <= len(records) <= 10_000:
        raise ValueError("expected 1..10000 aggregate records")
    rows = [DailyAggregate.model_validate(item) for item in records]
    keys = [(r.day, r.platform, r.workflow) for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate cohort within import")
    sql = ("INSERT INTO daily VALUES (" + ",".join(["?"]*12) + ") "
           "ON CONFLICT(day,platform,workflow) DO UPDATE SET " +
           ",".join(name+"=excluded."+name for name in METRICS))
    with connection(path) as db:
        db.executemany(sql, [(r.day.isoformat(), r.platform, r.workflow,
                               *[getattr(r,k) for k in METRICS]) for r in rows])
    return len(rows)

def ratio(n: int, d: int) -> float:
    return round(100*n/d, 2) if d else 0.0

def enrich(row: dict) -> dict:
    return {**row, "completion_pct":ratio(row["completed"], row["started"]),
            "conversion_pct":ratio(row["converted"], row["started"]),
            "error_pct":ratio(row["errors"], row["calls"]),
            "avg_call_ms":round(row["duration_ms"]/row["calls"],1) if row["calls"] else 0,
            "cost_usd":round(row["cost_micros"]/1_000_000,6)}

def report(path: Path, start: date, end: date, platform: str | None=None) -> dict:
    if end < start or (end-start).days >= MAX_DAYS:
        raise ValueError("date range must cover 1..366 days")
    if platform is not None and platform not in PLATFORMS:
        raise ValueError("unknown platform")
    where = "day BETWEEN ? AND ?" + (" AND platform=?" if platform else "")
    args = [start.isoformat(),end.isoformat()] + ([platform] if platform else [])
    sums = ",".join("COALESCE(SUM("+m+"),0) AS "+m for m in METRICS)
    with connection(path) as db:
        # All report components use one read snapshot.
        db.execute("BEGIN")
        total = enrich(dict(db.execute("SELECT "+sums+" FROM daily WHERE "+where,args).fetchone()))
        def group(column):
            return [enrich(dict(r)) for r in db.execute(
                f"SELECT {column}, {sums} FROM daily WHERE {where} GROUP BY {column} ORDER BY {column}",args)]
        days, platforms, workflows = group("day"), group("platform"), group("workflow")
    return {"start":start.isoformat(),"end":end.isoformat(),"platform":platform,
            "totals":total,"days":days,"platforms":platforms,"workflows":workflows,
            "funnel":[{"stage":k,"count":total[k]} for k in ("started","invoked","completed","converted")],
            "graph":[{"source":a,"target":b,"count":total[b]} for a,b in
                     zip(("started","invoked","completed"),("invoked","completed","converted"))]}

RUNBOOK = {
    "completion":("Review completion quality", "Review aggregate completion labels and approved evaluation cases before changing a workflow."),
    "reliability":("Review reliability", "Inspect internal service health summaries and prioritize known reliability issues."),
    "efficiency":("Review resource efficiency", "Compare approved evaluation results and token budgets before adjusting configuration."),
}
def recommendations(data: dict) -> list[dict]:
    total = data["totals"]
    if total["started"] < 100:
        return []
    checks = [
        ("completion", total["completion_pct"], 85, total["completion_pct"] < 85),
        ("reliability", total["error_pct"], 3, total["calls"] >= 100 and total["error_pct"] > 3),
        ("efficiency", total["avg_call_ms"], 1000, total["calls"] >= 100 and total["avg_call_ms"] > 1000),
    ]
    from hashlib import sha256
    out = []
    for rule, observed, threshold, triggered in checks:
        if triggered:
            key = json.dumps([rule,data["start"],data["end"],data["platform"],observed,threshold])
            out.append({"id":sha256(key.encode()).hexdigest()[:24],"rule":rule,
                        "title":RUNBOOK[rule][0],"recommendation":RUNBOOK[rule][1],
                        "observed":observed,"threshold":threshold,"status":"proposed"})
    return out

def save_review(path: Path, proposal: dict, decision: str, rationale: str) -> None:
    if decision not in ("approved","rejected") or not rationale.strip() or len(rationale)>500:
        raise ValueError("invalid decision or rationale")
    if not re.fullmatch(r"[a-f0-9]{24}",proposal["id"]):
        raise ValueError("invalid proposal id")
    with connection(path) as db:
        db.execute("INSERT INTO reviews(id,rule,decision,rationale) VALUES (?,?,?,?)",
                   (proposal["id"],proposal["rule"],decision,rationale.strip()))

def reviews(path: Path) -> list[dict]:
    with connection(path) as db:
        return [dict(r) for r in db.execute("SELECT id,rule,decision,created FROM reviews ORDER BY created DESC,id LIMIT 100")]

def demo_rows(end: date, days: int=30) -> list[dict]:
    if not 1<=days<=90:
        raise ValueError("demo range must be 1..90 days")
    rows=[]
    for i in range(days):
        for p, platform in enumerate(PLATFORMS):
            for w, workflow in enumerate(WORKFLOWS):
                started=30+((i*17+p*31+w*13)%100)+i*2+(5-p)*15
                invoked=started*94//100
                completed=invoked*(78+(p+w)%12)//100
                converted=completed*(24+w*10)//100
                calls=invoked*(2+w)
                rows.append(dict(day=(end-timedelta(days=days-1-i)).isoformat(),
                            platform=platform,workflow=workflow,started=started,invoked=invoked,
                            completed=completed,converted=converted,calls=calls,errors=calls*(2+p)%97//7,
                            duration_ms=calls*(650+w*300+p*30),tokens=calls*(100+w*80),
                            cost_micros=calls*(400+w*200)))
                rows[-1]["errors"]=min(calls, rows[-1]["errors"])
    return rows
