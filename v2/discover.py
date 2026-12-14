"""TEMPORARY (development only, removed before merge): find the EUR trading line per ISIN.

For every universe entry: Yahoo ISIN search, then try the given ticker and a few
alternatives on Xetra (.DE) and Euronext Amsterdam (.AS). Prints currency, the
name Yahoo reports, the number of closes and the first date. Writes
v2/evidence/discover_<date>.json.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import yaml

from v2 import sources as S
from v2.probe import name_match

ROOT = Path(__file__).resolve().parent
ALT = {  # alternative tickers to try when the first guess fails
    "XDUK": ["XDUK", "X010", "DBXX", "IUSZ", "SXRW", "CUKX"],
    "XMTW": ["XMTW", "DBX5", "XTWN"],
    "XMKO": ["XMKO", "DBX8", "XKOR"],
    "XSMI": ["XSMI", "DBXS", "XSWI"],
    "IQQB": ["IQQB", "IBZL"],
    "ZPRR": ["ZPRR", "R2US"],
    "XDEW": ["XDEW", "XDWE"],
    "SXR1": ["SXR1", "CPXJ"],
}


def main() -> None:
    uni = yaml.safe_load((ROOT / "universe.yml").read_text())["instruments"]
    today = date.today()
    start = today - timedelta(days=365 * 11)
    out = []
    for inst in uni:
        row = {"id": inst["id"], "isin": inst["isin"], "expected": inst["name"],
               "isin_search": S.yahoo_isin_symbols(inst["isin"]), "tries": []}
        tickers = ALT.get(inst["id"], [inst["id"]])
        syms = {m["symbol"].split(".")[0] for m in row["isin_search"] if m.get("symbol") and m["symbol"].endswith((".DE", ".AS"))}
        tickers += sorted(syms - set(tickers))
        for tk in tickers:
            for ex in ("Xetra", "Euronext Amsterdam"):
                r = S.yahoo(tk, ex, start, today)
                if not r.closes:
                    continue
                row["tries"].append({"ticker": tk, "exchange": ex, "currency": r.currency, "name": r.name,
                                     "n": len(r.closes), "first": min(r.closes), "last": max(r.closes),
                                     "name_match": name_match(inst["name"], r.name or "")})
                S.pause(0.3)
        print("DISCOVER " + json.dumps(row, ensure_ascii=False), flush=True)
        out.append(row)
    (ROOT / "evidence").mkdir(exist_ok=True)
    (ROOT / "evidence" / f"discover_{today:%Y%m%d}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
