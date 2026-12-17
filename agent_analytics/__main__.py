"""Local operator commands; no network collection or autonomous actions."""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path
from .core import demo_rows, import_rows, report, recommendations, save_review

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",type=Path,default=Path("data/analytics.sqlite"))
    sub=p.add_subparsers(dest="command",required=True)
    seed=sub.add_parser("demo")
    seed.add_argument("--end",type=date.fromisoformat,default=date.today())
    seed.add_argument("--days",type=int,default=30)
    imp=sub.add_parser("import")
    imp.add_argument("file",type=Path)
    for name in ("report","review"):
        cmd=sub.add_parser(name)
        cmd.add_argument("--start",type=date.fromisoformat,default=date.today()-timedelta(days=29))
        cmd.add_argument("--end",type=date.fromisoformat,default=date.today())
        if name=="review":
            cmd.add_argument("--id",required=True)
            cmd.add_argument("--decision",choices=["approved","rejected"],required=True)
            cmd.add_argument("--rationale",required=True)
    a=p.parse_args()
    if a.command=="demo":
        if a.db.exists():
            p.error("demo requires a new database; never mix demo and real reports")
        print(import_rows(a.db,demo_rows(a.end,a.days)))
    elif a.command=="import":
        if a.file.stat().st_size>16*1024*1024:
            p.error("import exceeds 16 MB")
        print(import_rows(a.db,json.loads(a.file.read_text())))
    else:
        result=report(a.db,a.start,a.end)
        proposals=recommendations(result)
        if a.command=="report":
            print(json.dumps({**result,"recommendations":proposals},indent=2))
        else:
            matched=next((x for x in proposals if x["id"]==a.id),None)
            if not matched:
                p.error("proposal no longer matches the report")
            save_review(a.db,matched,a.decision,a.rationale)
            print("Review recorded; no operational change applied.")

if __name__=="__main__":
    main()
