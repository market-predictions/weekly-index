"""Historical test of the v2 rules.

From €100,000 cash, weekly decisions over all available history (and each half,
as a rough stability check). This is NOT the track record; it shows what the
rules would have done.

Biases (disclosed): the universe was chosen in Dec 2026 (survivorship /
hindsight in fund selection); one price source family; costs are an estimate.
"""
from __future__ import annotations

import csv
import json
import math
from datetime import date, timedelta
from pathlib import Path

import yaml

from v2.engine import Prices, apply, benchmark_index, decide, scan

ROOT = Path(__file__).resolve().parent


def wednesdays(start: date, end: date) -> list[str]:
    d = start + timedelta(days=(2 - start.weekday()) % 7)
    out = []
    while d <= end:
        out.append(d.isoformat())
        d += timedelta(days=7)
    return out


def run(name: str, holdings: dict[str, int], cash: float, start: str, dates: list[str], prices: Prices, uni: list[dict], pol: dict) -> dict:
    """Value at `start`, then decide weekly on `dates` (all after start)."""
    weeks, trades_log, checks = [], [], []
    bidx = benchmark_index(prices, pol, [start] + dates)
    bench0 = bidx[start]
    start_value = round(cash + sum(sh * prices.close(i, start) for i, sh in holdings.items()), 2)
    for d in dates:
        p = pol
        opening = not holdings and bool(pol.get("opening"))
        if opening:  # opening week: invest all cash at once, as start.py does
            import copy
            p = copy.deepcopy(pol)
            p["turnover"]["max_instrument_changes_per_week"] = 99
            p["cash"]["max_net_deployment_per_week_pct_nav"] = 100
        sc = scan(prices, uni, p, d)
        dec = decide(d, holdings, cash, prices, uni, p, sc)
        holdings, cash = apply(holdings, cash, dec)
        if cash < -0.005:
            raise SystemExit(f"{name} {d}: negative cash {cash}")
        px = {i: prices.close(i, d) for i in holdings}
        nav = round(cash + sum(sh * px[i] for i, sh in holdings.items()), 2)
        w = {i: sh * px[i] / nav for i, sh in holdings.items()}
        sats = [i for i in holdings if next(u for u in uni if u["id"] == i)["sleeve"] == "satellite"]
        core = w.get(pol["core"]["equity"], 0) + w.get(pol["core"].get("bonds"), 0)
        n_changes = sum(1 for t in dec.trades if t["kind"] in ("entry", "exit") or (t["side"] == "sell" and t["id"] not in holdings))
        checks.append({
            "date": d,
            "opening": opening,
            "changes": n_changes,
            "max_sat_weight": round(max([w[i] for i in sats], default=0), 4),
            "n_sats": len(sats),
            "core_weight": round(core, 4),
            "cash_weight": round(cash / nav, 4),
        })
        for t in dec.trades:
            trades_log.append({"date": d, **{k: t[k] for k in ("id", "side", "shares", "price", "amount", "cost", "kind")},
                               "why": t["reason"].get("why"), "detail": t["reason"].get("detail")})
        weeks.append({"date": d, "nav": nav, "bench": round(bidx[d], 4), "regime": dec.regime,
                      "breadth": sc["breadth_pct"], "n_trades": len(dec.trades), "sats": ",".join(sorted(sats)),
                      "deferred": len(dec.deferred), "notes": " | ".join(dec.notes)})

    navs = [w["nav"] for w in weeks]
    total = navs[-1] / start_value - 1
    bench = weeks[-1]["bench"] / bench0 - 1
    peak, mdd = start_value, 0.0
    for v in navs:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1)
    rets = [navs[i] / navs[i - 1] - 1 for i in range(1, len(navs))]
    vol = (math.sqrt(sum((r - sum(rets) / len(rets)) ** 2 for r in rets) / (len(rets) - 1)) * math.sqrt(52)) if len(rets) > 2 else None
    traded = sum(t["amount"] for t in trades_log)
    rc_weeks = [c for c in checks if not c["opening"]] or checks  # the opening week is exempt from the weekly limits
    years = max((date.fromisoformat(dates[-1]) - date.fromisoformat(dates[0])).days / 365.25, 1 / 52)
    summary = {
        "run": name, "from": dates[0], "to": dates[-1], "weeks": len(dates),
        "start_value": start_value, "end_value": navs[-1],
        "return_pct": round(total * 100, 2), "benchmark_return_pct": round(bench * 100, 2),
        "max_drawdown_pct": round(mdd * 100, 2), "ann_vol_pct": round(vol * 100, 2) if vol else None,
        "instrument_changes": sum(c["changes"] for c in checks), "trades": len(trades_log),
        "turnover_per_year_pct": round(traded / (sum(navs) / len(navs)) / years * 100, 1),
        "costs_eur": round(sum(t["cost"] for t in trades_log), 2),
        "weeks_risk_off": sum(1 for w in weeks if w["regime"] == "risk_off"),
        "rule_checks": {
            "max_changes_in_a_week": max(c["changes"] for c in rc_weeks),
            "max_satellite_weight_pct": round(max(c["max_sat_weight"] for c in rc_weeks) * 100, 2),
            "max_satellites_held": max(c["n_sats"] for c in rc_weeks),
            "weeks_core_outside_40_60": sum(1 for c in rc_weeks if not 0.40 <= c["core_weight"] <= 0.60),
            "weeks_cash_above_5pct": sum(1 for c in rc_weeks if c["cash_weight"] > 0.05),
            "first_week_cash_at_or_below_5pct": next((c["date"] for c in rc_weeks if c["cash_weight"] <= 0.05), None),
        },
        "final_holdings": holdings, "final_cash": cash,
    }
    out = ROOT / "evidence"
    out.mkdir(exist_ok=True)
    (out / f"simulation_{name}.json").write_text(json.dumps({"summary": summary, "weeks": weeks, "checks": checks}, indent=1))
    with (out / f"simulation_{name}_trades.csv").open("w", newline="") as f:
        if trades_log:
            wr = csv.DictWriter(f, fieldnames=list(trades_log[0].keys()))
            wr.writeheader()
            wr.writerows(trades_log)
    print(f"\n=== {name}\n" + json.dumps(summary, indent=1))
    print("date | nav | regime | breadth | sats | trades | deferred | notes")
    for w in weeks:
        print(f"WEEK {name} {w['date']} | {w['nav']:,.0f} | {w['regime']} | {w['breadth']} | {w['sats']} | {w['n_trades']} | {w['deferred']} | {w['notes']}")
    return summary



def main() -> None:
    """Weekly Index: from €100,000 cash over all available history, and its two halves.

    Prices: state/prices.csv, or a fresh longer download when V2_SIM_YEARS is set
    (kept in memory; the saved state is not touched).
    """
    import os
    from v2 import market
    uni = [i for i in yaml.safe_load((ROOT / "universe.yml").read_text())["instruments"] if i.get("status") == "verified"]
    pol = yaml.safe_load((ROOT / "policy.yml").read_text())
    years = int(os.environ.get("V2_SIM_YEARS") or 0)
    rows = market.fetch_rows(years) if years else list(csv.DictReader((ROOT / "state" / "prices.csv").open()))
    prices = Prices(rows)
    last = date.today()
    # Start once the benchmark has 12 months of history (needed for its trend).
    bench_first = date.fromisoformat(prices.dates[pol["trend_reference"]][0])
    weeks = wednesdays(bench_first + timedelta(days=400), last)
    half = len(weeks) // 2
    out = {}
    for name, span in (("full", weeks), ("first_half", weeks[:half + 1]), ("second_half", weeks[half:])):
        out[name] = run(f"index_{name}", {}, 100000.0, span[0], span, prices, uni, pol)
    print("SIM_SUMMARY " + json.dumps({k: {x: v[x] for x in ("from", "to", "return_pct", "benchmark_return_pct", "max_drawdown_pct", "ann_vol_pct", "turnover_per_year_pct", "costs_eur", "weeks_risk_off")} for k, v in out.items()}))


if __name__ == "__main__":
    main()
