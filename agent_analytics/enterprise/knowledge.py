"""Bounded retrieval over curated, versioned analytics knowledge."""
from __future__ import annotations
from collections import Counter
from math import sqrt
import re

DOCUMENTS = (
    ("K01","Completion quality","completion funnel task successful incomplete","Compare completion rate across comparable cohorts; evaluate task label consistency on approved aggregate benchmarks."),
    ("K02","Reliability","error failure calls reliability","Compare failed-call rate with the approved service objective. Review internal health summaries before release decisions."),
    ("K03","Efficiency","latency cost token duration efficiency","Compare resource totals and mean call duration for equivalent workflows. Require a representative evaluation before changing a budget."),
    ("K04","Conversion","conversion commerce outcome acquisition","Define conversions consistently and compare the same business outcome at equivalent time windows."),
    ("K05","Privacy","privacy cohort aggregation retention","Publish only approved aggregate cohorts and enforce retention. Suppression is not differential privacy."),
)
EDGES = {"K01":("K04","K02"),"K02":("K03",),"K03":("K02",),"K04":("K01","K05"),"K05":("K01",)}

def vector(text: str) -> Counter:
    return Counter(re.findall(r"[a-z0-9]+",text.lower()))
def similarity(a: Counter, b: Counter) -> float:
    den=sqrt(sum(v*v for v in a.values())*sum(v*v for v in b.values()))
    return sum(v*b[k] for k,v in a.items())/den if den else 0.0
def retrieve(query: str, limit: int=3) -> list[dict]:
    if not 1<=limit<=5 or len(query)>300:
        raise ValueError("invalid retrieval limits")
    q=vector(query)
    ranked=sorted(((similarity(q,vector(text+" "+tags)),i,title,text) for i,title,tags,text in DOCUMENTS),reverse=True)
    return [{"id":i,"title":title,"text":text,"score":round(score,4)} for score,i,title,text in ranked if score>0][:limit]
def graph_retrieve(query: str) -> list[dict]:
    direct=retrieve(query)
    by_id={i:(title,text) for i,title,_,text in DOCUMENTS}
    seen={d["id"] for d in direct}
    out=[{**d,"relationship":"direct"} for d in direct]
    for item in direct:
        for i in EDGES.get(item["id"],()):
            if i not in seen:
                title,text=by_id[i];out.append({"id":i,"title":title,"text":text,"relationship":"related","from":item["id"]});seen.add(i)
    return out

def forecast(report: dict, horizon: int=7) -> dict:
    """Naive last-seven-observed-day mean; no missing-day zero imputation."""
    from datetime import date,timedelta
    if not 1<=horizon<=30: raise ValueError("invalid horizon")
    points=report["days"][-7:]
    if len(points)<7 or any((date.fromisoformat(b["day"])-date.fromisoformat(a["day"])).days!=1 for a,b in zip(points,points[1:])):
        return {"method":"last-seven-day mean","status":"insufficient consecutive observations","points":[]}
    end=date.fromisoformat(points[-1]["day"])
    if report["end"]!=end.isoformat():
        return {"method":"last-seven-day mean","status":"latest date does not reach selected end","points":[]}
    mean=round(sum(p["started"] for p in points)/7)
    return {"method":"last-seven-day mean","status":"baseline","points":[{"day":(end+timedelta(days=i)).isoformat(),"predicted_starts":mean} for i in range(1,horizon+1)]}
