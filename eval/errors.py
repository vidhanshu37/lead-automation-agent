"""Inspect the last evaluation database: python -m eval.errors"""
import sqlite3
from pathlib import Path

db = sqlite3.connect(Path(__file__).parent / "eval.db")
print("actions:", db.execute("select action, count(*) from activities group by action").fetchall())
print("activity time range:", db.execute("select min(created_at), max(created_at) from activities").fetchone())
for (detail,) in db.execute("select detail from activities where action = 'error' limit 3"):
    print("error:", detail)