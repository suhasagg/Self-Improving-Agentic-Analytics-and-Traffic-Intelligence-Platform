"""Export one static PNG per catalog report using only the synthetic demo dataset.

These are rendered report images, not browser captures. Run from repository root:
  PYTHONPATH=. python scripts/render_individual_reports.py
"""
from datetime import date,timedelta
from pathlib import Path
from collections import Counter
import argparse,tempfile,textwrap,math
from PIL import Image,ImageDraw
from agent_analytics.core import demo_rows,import_rows,report
from agent_analytics.report_catalog import build_catalog,CATEGORIES
from render_report_previews import BG,INK,MUTED,BLUE,TEAL,WHITE,LINE,text,rect,rule
from render_catalog_previews import formatted

W,H=1280,720

def axis_label(v,unit):
    if unit=="%":return f"{v:g}%"
    if unit=="USD/task":return f"${v:,.4f}"
    if unit=="USD":return f"${v:,.2f}"
    if abs(v)>=1_000_000:return f"{v/1_000_000:.1f}M"
    if abs(v)>=1_000:return f"{v/1_000:.1f}k"
    return f"{v:g}"

def graph_ceiling(points,unit):
    top=max((p["value"] for p in points if p["value"] is not None),default=0)
    if top<=0:return 1
    rough=top/4; exponent=10**math.floor(math.log10(rough))
    step=next(v*exponent for v in (1,2,2.5,5,10) if v*exponent>=rough)
    return step*4

def draw_single(r,data,path):
    im=Image.new("RGB",(W,H),BG);d=ImageDraw.Draw(im)
    d.rectangle((0,0, W,8),fill="#3159ce")
    text(d,(48,29),"AGENT INTELLIGENCE  /  "+r["category"].upper(),13,MUTED,True)
    text(d,(48,59),r["title"],32,INK,True)
    text(d,(48,107),r["description"],15,MUTED)
    text(d,(48,139),f'{data["start"]}  –  {data["end"]}  |  All reported platforms',13,MUTED)
    rect(d,(1031,30,1232,65),"#e0f5ee","#e0f5ee",17)
    text(d,(1131,47),"SYNTHETIC DATA",13,"#137d71",True,"mm")
    points=r["points"];good=[p for p in points if p["value"] is not None]
    color=TEAL if r["category"]=="Outcomes" else BLUE
    rect(d,(48,180,1232,657))
    text(d,(76,201),r["dimension"].capitalize()+" · "+r["unit"],19,INK,True)
    if not good:
        text(d,(76,267),"Insufficient observations",20,MUTED)
    elif r["kind"]=="series":
        hi=graph_ceiling(good,r["unit"]);x0=160;y0=538;chart_w=750;chart_h=282
        first=date.fromisoformat(points[0]["label"]);last=date.fromisoformat(points[-1]["label"])
        span=max(1,(last-first).days+1);step=chart_w/span
        for i in range(5):
            value=hi*i/4;y=y0-int(chart_h*i/4)
            rule(d,x0,y,chart_w);text(d,(x0-15,y),axis_label(value,r["unit"]),12,MUTED,False,"rm")
        for p in good:
            offset=(date.fromisoformat(p["label"])-first).days
            x=x0+int(offset*step);bar_h=int(p["value"]/hi*chart_h)
            if bar_h:d.rectangle((x,y0-bar_h,x+max(1,int(step*.78)),y0-1),fill=color)
        text(d,(x0,551),first.isoformat(),12,MUTED)
        text(d,(x0+chart_w,551),last.isoformat(),12,MUTED,False,"ra")
        rect(d,(937,240,1206,569),"#f6f8fc",LINE,10)
        text(d,(955,260),"Latest observation",14,MUTED,True)
        text(d,(955,288),formatted(good[-1]["value"],r["unit"]),21,INK,True)
        text(d,(955,326),good[-1]["label"],13,MUTED)
        rule(d,955,353,233)
        for i,(label,value) in enumerate([("Observed days",str(len(good))),("Minimum",formatted(min(p["value"] for p in good),r["unit"])),("Maximum",formatted(max(p["value"] for p in good),r["unit"]))]):
            text(d,(955,370+i*57),label,12,MUTED)
            text(d,(955,388+i*57),value,16,INK,True)
        text(d,(76,610),"Observed UTC days only. Absent dates are not counted as zero.",13,MUTED)
    else:
        x0=342;chart_w=650;maxv=100 if r["unit"]=="%" else graph_ceiling(good,r["unit"])
        text(d,(76,245),"Category",13,MUTED,True)
        for i in range(5):
            xx=x0+chart_w*i/4
            text(d,(int(xx),245),axis_label(maxv*i/4,r["unit"]),12,MUTED,False,"ma")
        text(d,(1202,245),"Value",13,MUTED,True,"ra")
        spacing=min(57,330/max(1,len(points)))
        for i,p in enumerate(points):
            y=int(282+i*spacing);label=p["label"]
            text(d,(76,y+9),label,15,INK,False,"lm")
            val=p["value"]
            if val is not None:
                rect(d,(x0,y,x0+chart_w,y+20),"#edf1f8","#edf1f8",4)
                n=round(chart_w*val/maxv)
                if n>0:rect(d,(x0,y,x0+n,y+20),color,color,4)
            text(d,(1202,y+10),formatted(val,r["unit"]),16,INK,True,"rm")
        text(d,(76,625),"Bars share a zero-based scale; displayed values are rounded for readability.",13,MUTED)
    text(d,(48,687),"Static report preview · Generated from the real aggregate report catalog · Not a browser screenshot",12,MUTED)
    # Indexed PNGs have compact, lossless geometry and legible text for README galleries.
    im.quantize(colors=192,dither=Image.Dither.NONE).save(path,optimize=True)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path("docs/report-library/individual"))
    p.add_argument("--end",type=date.fromisoformat,default=date(2026,12,17))
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        db=Path(folder)/"demo.sqlite";import_rows(db,demo_rows(args.end,30));data=report(db,args.end-timedelta(days=29),args.end)
        catalog=build_catalog(data)
        for r in catalog:draw_single(r,data,args.out/(r["id"]+".png"))
        lines=["# Individual report gallery","","One PNG per report, generated from synthetic aggregate data. These are static previews, not browser screenshots.","",
               f"Report period: {data['start']} to {data['end']}. Total: {len(catalog)} images.",""]
        for category in CATEGORIES:
            lines.extend(["## "+category,""])
            for r in catalog:
                if r["category"]!=category:continue
                lines.extend(["### "+r["title"],"",r["description"],"",f'![{r["title"]}]({r["id"]}.png)',""])
        lines.extend(["## Reproduce","","Run from the repository root: `PYTHONPATH=. python scripts/render_individual_reports.py`. Requires Pillow and the base Python dependencies.",""])
        (args.out/"README.md").write_text("\n".join(lines),encoding="utf-8")
if __name__=="__main__":main()
