"""Report library derived only from authorized coarse aggregate snapshots.

A report has a stable ID, named dimension, unit, and ordered points. Null means
the denominator or observations are missing; it is not a measured zero.
"""
from datetime import date,timedelta

CATEGORIES=("Acquisition","Outcomes","Operations","Economics","Trends","Data quality")
MAX_REPORTS=40

def div(n,d,scale=1):
    return round(n/d*scale,6) if d else None

def build_catalog(data:dict)->list[dict]:
    result=[]
    totals=data["totals"]
    def add(id,category,title,description,unit,dimension,points,kind="bar"):
        result.append({"id":id,"category":category,"title":title,"description":description,
                       "unit":unit,"dimension":dimension,"kind":kind,
                       "points":[{"label":str(k),"value":v} for k,v in points]})
    def grouped(id,cat,title,desc,unit,group,metric,kind="bar"):
        dim={"platforms":"platform","workflows":"workflow","days":"day"}[group]
        add(id,cat,title,desc,unit,dim,[(r[dim],metric(r)) for r in data[group]],kind)
    p="platforms";w="workflows";d="days"
    grouped("platform-volume","Acquisition","Task starts by platform","Application-reported platform categories.","tasks",p,lambda r:r["started"])
    grouped("platform-share","Acquisition","Platform share","Platform starts divided by all selected starts.","%",p,lambda r:div(r["started"],totals["started"],100))
    grouped("workflow-volume","Acquisition","Task starts by workflow","Volume by approved workflow category.","tasks",w,lambda r:r["started"])
    grouped("workflow-share","Acquisition","Workflow mix","Share of selected task starts.","%",w,lambda r:div(r["started"],totals["started"],100))
    add("funnel","Outcomes","Journey stage totals","Coarse count of tasks reaching each reported stage.","tasks","stage",[(r["stage"],r["count"]) for r in data["funnel"]])
    stages=("started","invoked","completed","converted")
    add("stage-dropoff","Outcomes","Stage drop-off","Previous stage minus next stage; not a reconstructed user journey.","tasks","transition",[(a+" → "+b,totals[a]-totals[b]) for a,b in zip(stages,stages[1:])])
    add("stage-progression","Outcomes","Stage progression","Tasks reaching next stage / preceding stage.","%","transition",[(a+" → "+b,div(totals[b],totals[a],100)) for a,b in zip(stages,stages[1:])])
    grouped("platform-completion","Outcomes","Completion by platform","Completed tasks / starts.","%",p,lambda r:div(r["completed"],r["started"],100))
    grouped("workflow-completion","Outcomes","Completion by workflow","Completed tasks / starts.","%",w,lambda r:div(r["completed"],r["started"],100))
    grouped("platform-conversion","Outcomes","Conversion by platform","Converted tasks / starts.","%",p,lambda r:div(r["converted"],r["started"],100))
    grouped("workflow-conversion","Outcomes","Conversion by workflow","Converted tasks / starts.","%",w,lambda r:div(r["converted"],r["started"],100))
    grouped("platform-calls","Operations","Tool calls by platform","Total reported tool invocations.","calls",p,lambda r:r["calls"])
    grouped("platform-errors","Operations","Failed calls by platform","Reported failed calls, not security incidents.","calls",p,lambda r:r["errors"])
    grouped("platform-error-rate","Operations","Call error rate by platform","Failed calls / total calls.","%",p,lambda r:div(r["errors"],r["calls"],100))
    grouped("platform-latency","Operations","Mean call duration by platform","Total call duration / calls; not a latency percentile.","ms",p,lambda r:div(r["duration_ms"],r["calls"]))
    grouped("workflow-call-intensity","Operations","Calls per started task","Calls / started tasks by workflow.","calls/task",w,lambda r:div(r["calls"],r["started"]))
    grouped("platform-tokens","Economics","Tokens by platform","Reported total input plus output tokens.","tokens",p,lambda r:r["tokens"])
    grouped("platform-cost","Economics","Reported cost by platform","Reported aggregate costs in USD.","USD",p,lambda r:div(r["cost_micros"],1_000_000))
    grouped("workflow-cost-share","Economics","Cost allocation by workflow","Workflow reported cost / selected total cost.","%",w,lambda r:div(r["cost_micros"],totals["cost_micros"],100))
    grouped("cost-per-completion","Economics","Cost per completed task","Reported USD cost / completed tasks by workflow.","USD/task",w,lambda r:div(r["cost_micros"],r["completed"]*1_000_000))
    grouped("tokens-per-call","Economics","Tokens per tool call","Reported tokens / calls by platform.","tokens/call",p,lambda r:div(r["tokens"],r["calls"]))
    grouped("daily-starts","Trends","Daily task starts","UTC observed day totals; absent days remain unavailable.","tasks",d,lambda r:r["started"],"series")
    grouped("daily-completion","Trends","Daily completion rate","Completed / started for observed UTC days.","%",d,lambda r:div(r["completed"],r["started"],100),"series")
    grouped("daily-cost","Trends","Daily reported cost","Observed UTC day cost; no missing-day imputation.","USD",d,lambda r:div(r["cost_micros"],1_000_000),"series")
    grouped("daily-error-rate","Trends","Daily call error rate","Failed calls / calls for observed UTC days.","%",d,lambda r:div(r["errors"],r["calls"],100),"series")
    end=date.fromisoformat(data["end"]);start=date.fromisoformat(data["start"])
    days={r["day"]:r for r in data["days"]}
    expected=(end-start).days+1
    recent=[(end-timedelta(days=i)).isoformat() for i in range(7)]
    previous=[(end-timedelta(days=i)).isoformat() for i in range(7,14)]
    comparison=[]
    if all(k in days for k in recent+previous):
        comparison=[("Previous 7 days",sum(days[k]["started"] for k in previous)),
                    ("Latest 7 days",sum(days[k]["started"] for k in recent))]
    add("week-comparison","Trends","Seven-day activity comparison","Two complete adjacent seven-day windows required; no imputation.","tasks","window",comparison)
    add("observed-day-coverage","Data quality","Observed-day coverage","Day presence only; not completeness of each source or cohort.","days","coverage",[("Observed",len(days)),("Missing",expected-len(days))])
    add("category-coverage","Data quality","Reported category coverage","Number of distinct reported categories, not unique agents or identities.","categories","dimension",[("Platform categories",len(data["platforms"])),("Workflow categories",len(data["workflows"]))])
    assert len(result)<=MAX_REPORTS
    return result
