"""TEMPORARY: list suspicious daily moves (>12%) per instrument over the long history."""
import json
from v2 import market
from v2 import sources as S
from datetime import date, timedelta
rows = market.fetch_rows(11)
by = {}
for r in rows:
    by.setdefault(r["id"], []).append((r["date"], r["close"]))
for k, v in by.items():
    v.sort()
    jumps = [(v[i][0], v[i-1][1], v[i][1], round((v[i][1]/v[i-1][1]-1)*100, 1)) for i in range(1, len(v)) if abs(v[i][1]/v[i-1][1]-1) > 0.12]
    print("JUMPS", k, len(v), json.dumps(jumps[:12]))
for tk, ex in (("EUNL", "Xetra"), ("IWDA", "Euronext Amsterdam")):
    r = S.yahoo(tk, ex, date.today() - timedelta(days=4050), date.today())
    c = sorted(r.closes.items())
    print("SERIES", tk, r.currency, r.name, len(c), json.dumps(c[::63]))
