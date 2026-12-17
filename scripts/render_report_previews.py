"""Render reproducible PNG previews from the project's actual synthetic report data.

These are report artwork exports, not browser screenshots. No real traffic data
is used; the generator creates a fresh temporary demo database.
"""
from datetime import date, timedelta
from pathlib import Path
import argparse
import tempfile
from PIL import Image, ImageDraw, ImageFont
from agent_analytics.core import demo_rows, import_rows, report, recommendations
from agent_analytics.enterprise.knowledge import forecast, graph_retrieve

W, H = 1440, 960
BG, INK, MUTED, BLUE, TEAL, WHITE, LINE = "#f4f6fa","#17243b","#65758d","#4169e1","#1ca69b","#ffffff","#dfe5ef"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans"
def f(n, b=False):
    try: return ImageFont.truetype(FONT+("-Bold.ttf" if b else ".ttf"), n)
    except OSError: return ImageFont.load_default(size=n)
def fmt(x): return f"{x:,}"
def percent(x):return f"{x:.1f}%"
def money(x): return f"${x:,.2f}"
def text(d, xy, s, n=18, col=INK, bold=False, anchor=None):
    d.text(xy,str(s),font=f(n,bold),fill=col,anchor=anchor)
def rect(d, box, fill=WHITE, stroke=LINE, radius=14):
    d.rounded_rectangle(box, radius, fill=fill, outline=stroke)
def rule(d,x,y,w): d.line((x,y,x+w,y),fill=LINE,width=1)
def shell(title,desc,window,selected):
    im=Image.new("RGB",(W,H),BG);d=ImageDraw.Draw(im)
    d.rectangle((0,0,236,H),fill="#101e33")
    rect(d,(20,28,61,69),"#5078f5","#5078f5",10);text(d,(40,49),"A",25,WHITE,True,"mm")
    text(d,(73,30),"Agent Intelligence",15,WHITE,True)
    text(d,(73,53),"Analytics workspace",12,"#9aa9bc")
    for i, item in enumerate(["Overview","Acquisition","Agent journeys","Resource usage","Evaluation insights"]):
        y=120+i*48
        if item==selected:rect(d,(16,y,220,y+40),"#223650","#223650",7)
        text(d,(30,y+10),item,15,WHITE if item==selected else "#c0cee3",item==selected)
    text(d,(23,891),"Aggregate telemetry",14,WHITE)
    text(d,(23,916),"Synthetic preview",12,"#9aa9bc")
    text(d,(270,30),"ANALYTICS / "+selected.upper(),12,MUTED,True)
    text(d,(270,54),title,34,INK,True)
    text(d,(270,104),desc,16,MUTED)
    rect(d,(1182,38,1408,74),"#e0f5ee","#e0f5ee",18);text(d,(1295,56),"SYNTHETIC REPORT",13,"#137d71",True,"mm")
    text(d,(270,145),window,14,MUTED)
    text(d,(270,928),"Generated from demo report API data · Static report preview, not a browser capture",13,MUTED)
    return im,d
def card(d,x,y,w,h,title,subtitle=""):
    rect(d,(x,y,x+w,y+h));text(d,(x+21,y+18),title,20,INK,True)
    if subtitle:text(d,(x+21,y+47),subtitle,13,MUTED)
def bar(d,x,y,w,title,amount,ratio,color=BLUE):
    text(d,(x,y),title,15);text(d,(x+w,y),amount,15,INK,True,"ra")
    rect(d,(x,y+26,x+w,y+36),"#edf1f8","#edf1f8",5)
    if ratio>0:rect(d,(x,y+26,x+max(5,int(w*min(1,ratio))),y+36),color,color,5)
def kpis(d,t):
    for i,(label,value,caption) in enumerate([("Task starts",fmt(t["started"]),"Reported starts"),("Task completion",percent(t["completion_pct"]),fmt(t["completed"])+" completed"),("Conversion",percent(t["conversion_pct"]),fmt(t["converted"])+" converted"),("Reported cost",money(t["cost_usd"]),fmt(t["tokens"])+" tokens")]):
        x=270+i*287
        rect(d,(x,185,x+275,307));text(d,(x+18,204),label,15,MUTED)
        text(d,(x+18,235),value,32,INK,True);text(d,(x+18,279),caption,13,MUTED)
def overview(r,output):
    win=f'{r["start"]} to {r["end"]}  |  All platforms'
    im,d=shell("Agent activity","Understand aggregate task outcomes, platform mix and resource efficiency.",win,"Overview")
    t=r["totals"];kpis(d,t)
    card(d,270,324,630,310,"Task activity","Started and completed tasks by date")
    days=r["days"];maxn=max(x["started"] for x in days)
    x0,y0=301,570;chartw=568
    for i,row in enumerate(days):
        x=x0+int(i*chartw/len(days));bw=max(3,int(chartw/len(days)/2)-1)
        d.rectangle((x,y0-int(164*row["started"]/maxn),x+bw,y0),fill=BLUE)
        d.rectangle((x+bw+1,y0-int(164*row["completed"]/maxn),x+2*bw+1,y0),fill=TEAL)
    rule(d,x0,y0,chartw)
    text(d,(x0,578),r["start"],11,MUTED);text(d,(x0+chartw,578),r["end"],11,MUTED,False,"ra")
    d.rectangle((x0,605,x0+12,617),fill=BLUE);text(d,(x0+20,602),"Started",13,MUTED)
    d.rectangle((x0+100,605,x0+112,617),fill=TEAL);text(d,(x0+120,602),"Completed",13,MUTED)
    card(d,916,324,492,310,"Platform acquisition","Reported platform mix by task starts")
    for i,p in enumerate(sorted(r["platforms"],key=lambda v:-v["started"])):
        bar(d,938,397+i*37,448,p["platform"],fmt(p["started"]),p["started"]/t["started"])
    card(d,270,650,630,260,"Journey conversion funnel","Aggregate task-stage counts")
    for i,p in enumerate(r["funnel"]):bar(d,292,723+i*44,586,p["stage"].capitalize(),fmt(p["count"]),p["count"]/t["started"],TEAL)
    card(d,916,650,492,260,"Workflow outcomes","Task starts and completion rates")
    for i,p in enumerate(r["workflows"]):bar(d,938,723+i*44,448,p["workflow"].capitalize(),percent(p["completion_pct"]),p["completion_pct"]/100)
    im.save(output,optimize=True)
def resources(r,output):
    im,d=shell("Resource usage","Reported calls, error rates, mean latency, tokens and cost by platform.",f'{r["start"]} to {r["end"]}  |  All platforms',"Resource usage")
    t=r["totals"];kpis(d,t)
    card(d,270,324,1138,390,"Reliability and resource usage","All values are computed from the same aggregate report")
    x=[292,589,754,909,1085,1384];labels=["PLATFORM","CALLS","ERRORS","MEAN LATENCY","TOKENS","COST (USD)"]
    for i,h in enumerate(labels):text(d,(x[i],400),h,13,MUTED,True,None if i==0 else "ra")
    for i,p in enumerate(r["platforms"]):
        y=431+i*40;rule(d,292,y-7,1091)
        vals=[p["platform"],fmt(p["calls"]),percent(p["error_pct"]),f'{p["avg_call_ms"]:,.1f} ms',fmt(p["tokens"]),money(p["cost_usd"])]
        for j,v in enumerate(vals):text(d,(x[j],y),v,15,INK,j==0,None if j==0 else "ra")
    card(d,270,730,1138,180,"Aggregate reporting definitions")
    for i,(a,b) in enumerate([("Error rate","Failed calls / total calls"),("Mean latency","Sum of call duration / calls"),("Reported cost","Sum of USD cost micro-units")]):
        xx=292+i*364;text(d,(xx,790),a,17,INK,True);text(d,(xx,830),b,13,MUTED)
    im.save(output,optimize=True)
def insights(r,output):
    im,d=shell("Evaluation insights","Evidence-based recommendations and a transparent baseline forecast.",f'{r["start"]} to {r["end"]}  |  All platforms',"Evaluation insights")
    items=recommendations(r); pred=forecast(r)
    card(d,270,185,710,724,"Recommendations","No changes are automatically applied.")
    for i,p in enumerate(items[:3]):
        yy=260+i*200;rect(d,(292,yy,958,yy+180),"#fafbfe")
        text(d,(309,yy+14),p["title"],18,INK,True)
        text(d,(309,yy+46),f'Observed {p["observed"]}  |  Threshold {p["threshold"]}',15,MUTED)
        import textwrap
        for j,line in enumerate(textwrap.wrap(p["recommendation"],width=77)):
            text(d,(309,yy+76+j*21),line,14)
        ids=", ".join(x["id"] for x in graph_retrieve(p["rule"]))
        text(d,(309,yy+148),"PENDING REVIEW   ·   Source IDs: "+ids,12,"#866215",True)
    card(d,996,185,412,724,"Baseline forecast",pred["method"])
    text(d,(1018,260),pred["status"].capitalize(),14,MUTED)
    for i,p in enumerate(pred["points"]):
        text(d,(1018,310+i*61),p["day"],15,MUTED)
        text(d,(1386,310+i*61),fmt(p["predicted_starts"]),19,INK,True,"ra")
        rule(d,1018,344+i*61,368)
    text(d,(1018,772),"Estimate of task starts; not a guarantee.",13,MUTED)
    im.save(output,optimize=True)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--out",type=Path,default=Path("docs/report-previews"));parser.add_argument("--end",type=date.fromisoformat,default=date(2026,12,17));args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"example.sqlite";import_rows(path,demo_rows(args.end,30));data=report(path,args.end-timedelta(days=29),args.end)
        overview(data,args.out/"overview.png");resources(data,args.out/"resources.png");insights(data,args.out/"insights.png")
if __name__=="__main__":main()
