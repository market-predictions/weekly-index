"""Open the model portfolio: invest the starting cash at one Wednesday close.

Run once (decided 2026-12-14: fresh start with €100,000, no carried-over history).
Uses the normal rules of policy.yml, except that the first week may make every
change and invest all cash at once (otherwise opening from cash takes ~14 weeks).
Refuses to run when a saved state already exists.

Environment: V2_START_DATE (YYYY-MM-DD, a Wednesday; default: the latest completed Wednesday).
"""
from __future__ import annotations

import copy
import csv
import json
import os
from pathlib import Path

import yaml

from v2 import market
from v2.engine import Prices, apply, decide, scan
from v2.run_weekly import report_date

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "state"


def _write(name: str, rows: list[dict]) -> None:
    with (STATE / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    if (STATE / "history.csv").exists():
        raise SystemExit("START_BLOCKED: state already exists; the portfolio is opened only once")
    d = os.environ.get("V2_START_DATE") or report_date()
    market.main()
    prices = Prices(list(csv.DictReader((STATE / "prices.csv").open())))
    uni_all = yaml.safe_load((ROOT / "universe.yml").read_text())["instruments"]
    by = {i["id"]: i for i in uni_all}
    uni = [i for i in uni_all if i.get("status") == "verified"]
    pol = yaml.safe_load((ROOT / "policy.yml").read_text())
    cash0 = float(pol["opening"]["start_cash_eur"])
    if any(prices.close(i, d, max_stale_days=2) is None for i in pol["benchmark"]["weights"]):
        raise SystemExit(f"START_BLOCKED: no benchmark close for {d}")

    opening = copy.deepcopy(pol)  # first week only: no limit on changes or deployment
    opening["turnover"]["max_instrument_changes_per_week"] = 99
    opening["cash"]["max_net_deployment_per_week_pct_nav"] = 100
    sc = scan(prices, uni, opening, d)
    dec = decide(d, {}, cash0, prices, uni, opening, sc)
    hold, cash = apply({}, cash0, dec)
    px = {i: prices.close(i, d, max_stale_days=2) for i in hold}
    invested = round(sum(sh * px[i] for i, sh in hold.items()), 2)
    nav = round(cash + invested, 2)

    STATE.mkdir(exist_ok=True)
    _write("trades.csv", [{"date": d, "type": "opening_cash", "id": "CASH", "isin": "", "shares": "", "price_eur": "",
                           "amount_eur": cash0, "reason": "starting capital"}] + [{
        "date": d, "type": t["side"], "id": t["id"], "isin": by[t["id"]]["isin"], "shares": t["shares"],
        "price_eur": round(t["price"], 4), "amount_eur": t["amount"], "reason": f"opening: {t['reason'].get('why')}: {t['reason'].get('detail')}",
    } for t in dec.trades])
    _write("valuations.csv", [{
        "date": d, "id": i, "isin": by[i]["isin"], "shares": sh, "close_date": d, "close": round(px[i], 4),
        "value_eur": round(sh * px[i], 2), "price_status": "opening",
    } for i, sh in sorted(hold.items())])
    _write("history.csv", [{
        "date": d, "nav_eur": nav, "cash_eur": round(cash, 2), "invested_eur": invested,
        "benchmark_close": prices.close(pol["trend_reference"], d, max_stale_days=2), "source": "opening",
        "cum_return_pct": 0.0, "week_return_pct": 0.0, "benchmark_cum_return_pct": 0.0, "benchmark_index": 100.0,
    }])
    (STATE / "portfolio.json").write_text(json.dumps({
        "as_of": d, "cash_eur": round(cash, 2), "nav_eur": nav, "track_record_start": d,
        "positions": [{"id": i, "isin": by[i]["isin"], "exchange": by[i]["exchange"], "shares": sh} for i, sh in sorted(hold.items())],
    }, indent=1) + "\n")
    print(f"OPENED {d} regime={dec.regime} nav={nav} cash={cash:.2f} costs={sum(t['cost'] for t in dec.trades):.2f}")
    for t in dec.trades:
        print(f"  {t['side']} {t['id']} {t['shares']} @ {t['price']:.4f} = {t['amount']:.2f} ({t['reason'].get('why')}: {t['reason'].get('detail')})")


if __name__ == "__main__":
    main()
