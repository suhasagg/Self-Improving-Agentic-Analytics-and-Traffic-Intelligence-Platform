"""Export the six report-library categories from an isolated synthetic dataset.

The resulting PNGs are static report previews, not browser screenshots.
"""
import argparse,tempfile,textwrap
from datetime import date,timedelta
from pathlib import Path
from PIL import Image,ImageDraw
from agent_analytics.core import demo_rows,import_rows,report
from agent_analytics.report_catalog import build_catalog,CATEGORIES
from render_report_previews import BG,INK,MUTED,BLUE,TEAL,WHITE,LINE,text,rect,rule

WIDTH=1440
CARD_W=548
CARD_H=305

def formatted(v,unit):
    if v is None:return "Unavailable"
    if unit=="%":return f"{v:.1f}%"
    if unit=="USD":return f"${v:,.2f}"
    if unit=="USD/task":return f"${v:,.4f}"
    if unit in ("tasks","calls","tokens","days","categories"):return f"{v:,.0f} "+unit
    return f"{v:,.2f} "+unit

def draw_report(d,r,x,y):
    rect(d,(x,y,x+CARD_W,y+CARD_H))
    text(d,(x+17,y+14),r["title"],19,INK,True)
    desc=textwrap.wrap(r["description"],width=65)
    for i,line in enumerate(desc[:2]):text(d,(x+17,y+44+i*17),line,12,MUTED)
    good=[p for p in r["points"] if p["value"] is not None]
    if not good:
        text(d,(x+17,y+100),"Insufficient observations",15,MUTED);return
    hi=100 if r["unit"]=="%" else max(p["value"] for p in good) or 1
    if r["kind"]=="series":
        last=date.fromisoformat(r["points"][-1]["label"]);first=date.fromisoformat(r["points"][0]["label"])
        span=(last-first).days+1;step=(CARD_W-40)/max(1,span)
        baseline=y+237
        for p in good:
            offset=(date.fromisoformat(p["label"])-first).days
            left=x+20+int(offset*step)
            d.rectangle((left,baseline-int(p["value"]/hi*125),left+max(1,int(step*.75)),baseline),fill=BLUE)
        rule(d,x+20,baseline,CARD_W-40)
        text(d,(x+20,y+243),first.isoformat(),11,MUTED)
        text(d,(x+CARD_W-20,y+243),last.isoformat(),11,MUTED,False,"ra")
        text(d,(x+20,y+271),"Latest observed: "+formatted(good[-1]["value"],r["unit"]),13,INK,True)
        return
    for i,p in enumerate(r["points"]):
        yy=y+87+i*32
        text(d,(x+17,yy),p["label"].replace("→","→"),13,INK)
        text(d,(x+CARD_W-17,yy),formatted(p["value"],r["unit"]),13,INK,True,"ra")
        if p["value"] is not None:
            rect(d,(x+17,yy+19,x+CARD_W-17,yy+25),"#edf1f8","#edf1f8",3)
            length=int((CARD_W-34)*p["value"]/hi)
            if length:
                rect(d,(x+17,yy+19,x+17+length,yy+25),TEAL if r["category"]=="Outcomes" else BLUE,TEAL if r["category"]=="Outcomes" else BLUE,3)
def draw_category(category,data,reports,out):
    rows=(len(reports)+1)//2;height=max(960,190+rows*(CARD_H+15)+60)
    im=Image.new("RGB",(WIDTH,height),BG);d=ImageDraw.Draw(im)
    d.rectangle((0,0,236,height),fill="#101e33")
    rect(d,(20,28,61,69),"#5078f5","#5078f5",10);text(d,(40,49),"A",25,WHITE,True,"mm")
    text(d,(73,30),"Agent Intelligence",15,WHITE,True);text(d,(73,53),"Report library",12,"#9aa9bc")
    for i,name in enumerate(CATEGORIES):
        y=120+i*48
        if name==category:rect(d,(16,y,220,y+40),"#223650","#223650",7)
        text(d,(30,y+10),name,15,WHITE if name==category else "#c0cee3",name==category)
    text(d,(20,height-47),"Static synthetic-data preview",12,"#9aa9bc")
    text(d,(270,30),"ANALYTICS / REPORT LIBRARY",13,MUTED,True)
    text(d,(270,56),category+" analytics",34,INK,True)
    text(d,(270,105),f'{len(reports)} reports  ·  {data["start"]} to {data["end"]}  ·  All platforms',16,MUTED)
    rect(d,(1190,41,1395,78),"#e0f5ee","#e0f5ee",18);text(d,(1293,59),"SYNTHETIC REPORT",12,"#137d71",True,"mm")
    for i,r in enumerate(reports):
        draw_report(d,r,270+(i%2)*(CARD_W+15),155+(i//2)*(CARD_H+15))
    text(d,(270,height-32),"Generated from the report catalog · Bars scaled within each report · No real user data · Not a browser screenshot",12,MUTED)
    im.save(out,optimize=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,default=Path("docs/report-library"));p.add_argument("--end",type=date.fromisoformat,default=date(2026,12,17));args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"demo.sqlite";import_rows(path,demo_rows(args.end,30));data=report(path,args.end-timedelta(days=29),args.end)
        catalog=build_catalog(data)
        for category in CATEGORIES:
            draw_category(category,data,[r for r in catalog if r["category"]==category],args.out/(category.lower().replace(" ","-")+".png"))
if __name__=="__main__":main()
