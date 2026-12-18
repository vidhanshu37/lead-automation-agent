"""Show why the last evaluated model routed some cases the way it did: python -m eval.why 7 19 29"""
import sqlite3
import sys
from pathlib import Path

db = sqlite3.connect(Path(__file__).parent / "eval.db")
for case in sys.argv[1:]:
    row = db.execute(
        "select a.detail from activities a join events e on e.lead_id = a.lead_id "
        "where e.event_id = ? and a.action = 'decision' order by a.id desc limit 1", (f"eval-{case}",)).fetchone()
    print(case, row[0] if row else "no decision recorded")