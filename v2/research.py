"""Research: which satellite rules give more return (alpha) without much worse risk?

Fixed in advance (2026-12-14), before looking at any result:
- Five variants (below), chosen from first principles: more weight in the satellites
  (more active share), fewer but larger satellites, and the classic 12-1 momentum
  (skip the last month) with a lower replacement margin.
- History: ~10 years. VWCE only exists since 2019, so here the core and the benchmark
  are iShares Core MSCI World (IWDA, since 2009) — a close proxy for world equity.
- Train 2017–2021, test 2022–2026, each period started from €100,000 cash.
- Selection rule (train only): highest excess return per year over the benchmark, among
  variants whose maximum drawdown is at most 5 points worse than the benchmark's.
  The test period is then reported for every variant, chosen or not.

Writes v2/evidence/research_rules_<date>.json. Not a track record; the universe was
chosen in December 2026 (hindsight bias).
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import math
import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

import yaml

from v2 import market
from v2 import simulate as sim
from v2.engine import Prices

ROOT = Path(__file__).resolve().parent
TRAIN_END = "2021-12-31"
BROKEN_BEFORE = {k: "2017-06-05" for k in ("IS3Q", "IS3S", "IS3R", "IQQ0")}
DD_TOLERANCE_PTS = 5.0

VARIANTS = {
    "V0_baseline":      {},
    "V1_active":        {"satellites": {"weight_each": 0.13, "max_weight_each": 0.15}},
    "V2_concentrated":  {"satellites": {"count": {"risk_on": 4, "risk_off": 2}, "weight_each": 0.19, "max_weight_each": 0.22}},
    "V3_active_12_1":   {"satellites": {"weight_each": 0.13, "max_weight_each": 0.15, "replacement_margin_pts": 15}, "scoring": {"skip_days": 21}},
    "V4_conc_12_1":     {"satellites": {"count": {"risk_on": 4, "risk_off": 2}, "weight_each": 0.19, "max_weight_each": 0.22, "replacement_margin_pts": 15},
                         "scoring": {"skip_days": 21}},
    # Added AFTER seeing the results above (post hoc, so weaker evidence): every variant trailed,
    # plausibly because "one satellite per region" forces money away from the US in a decade of US
    # leadership. Same as V2 but without the one-per-region limit (styles stay one each).
    "P1_conc_no_region_limit_posthoc": {"satellites": {"count": {"risk_on": 4, "risk_off": 2}, "weight_each": 0.19, "max_weight_each": 0.22},
                                        "_no_region_limit": True},
}


def merged(base: dict, patch: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in patch.items():
        if isinstance(v, dict):
            out[k] = merged(out.get(k, {}), v)
        else:
            out[k] = v
    return out


def stats(s: dict, weeks: list[dict]) -> dict:
    nav = [w["nav"] for w in weeks]
    b = [w["bench"] for w in weeks]
    yrs = len(nav) / 52
    rp = [nav[i] / nav[i - 1] - 1 for i in range(1, len(nav))]
    rb = [b[i] / b[i - 1] - 1 for i in range(1, len(b))]
    ex = [x - y for x, y in zip(rp, rb)]
    mu = sum(ex) / len(ex)
    te = math.sqrt(sum((x - mu) ** 2 for x in ex) / (len(ex) - 1)) * math.sqrt(52)

    def dd(x):
        pk, m = x[0], 0.0
        for y in x:
            pk = max(pk, y)
            m = min(m, y / pk - 1)
        return round(m * 100, 2)

    cagr = (nav[-1] / nav[0]) ** (1 / yrs) - 1
    bcagr = (b[-1] / b[0]) ** (1 / yrs) - 1
    years = {}
    for w0, w1 in zip(weeks, weeks[1:]):
        y = w1["date"][:4]
        years.setdefault(y, [1.0, 1.0])
        years[y][0] *= w1["nav"] / w0["nav"]
        years[y][1] *= w1["bench"] / w0["bench"]
    return {"from": s["from"], "to": s["to"], "cagr_pct": round(cagr * 100, 2), "bench_cagr_pct": round(bcagr * 100, 2),
            "excess_pct_per_year": round((cagr - bcagr) * 100, 2), "tracking_error_pct": round(te * 100, 2),
            "t_stat": round(mu * 52 / te * math.sqrt(yrs), 2) if te else None,
            "max_drawdown_pct": dd(nav), "bench_max_drawdown_pct": dd(b), "ann_vol_pct": s["ann_vol_pct"],
            "turnover_per_year_pct": s["turnover_per_year_pct"], "costs_eur": s["costs_eur"], "weeks_risk_off": s["weeks_risk_off"],
            "years_beating_benchmark": f"{sum(1 for v in years.values() if v[0] > v[1])} of {len(years)}",
            "by_year_excess_pts": {y: round((v[0] - v[1]) * 100, 1) for y, v in years.items()}}


def main() -> None:
    uni_all = yaml.safe_load((ROOT / "universe.yml").read_text())["instruments"]
    uni = [i for i in uni_all if i.get("status") == "verified"]
    base = yaml.safe_load((ROOT / "policy.yml").read_text())
    base = merged(base, {"trend_reference": "IWDA", "core": {"equity": "IWDA"}})
    base["benchmark"] = {"label": "IWDA (research proxy)", "weights": {"IWDA": 1.0}}  # replace, never merge, the weights
    uni = [dict(i, sleeve="core") if i["id"] == "IWDA" else i for i in uni if i["id"] != "VWCE"]
    rows = market.fetch_rows(int(os.environ.get("V2_SIM_YEARS") or 11))
    # Data repair (documented): the four MSCI World factor lines jump ~12.7% on 2017-06-05 and stay there
    # (a level break in Yahoo's history, not a market move). Their earlier closes are dropped.
    rows = [r for r in rows if not (r["id"] in BROKEN_BEFORE and r["date"] < BROKEN_BEFORE[r["id"]])]
    prices = Prices(rows)
    first = date.fromisoformat(prices.dates["IWDA"][0]) + timedelta(days=400)
    weeks = sim.wednesdays(first, date.today())
    train = [d for d in weeks if d <= TRAIN_END]
    test = [d for d in weeks if d > TRAIN_END]
    out = {"design": __doc__, "variants": VARIANTS, "train": {}, "test": {}, "full": {}}
    for name, patch in VARIANTS.items():
        pol = merged(base, {k: v for k, v in patch.items() if not k.startswith("_")})
        u = [{k: v for k, v in i.items() if k != "region"} for i in uni] if patch.get("_no_region_limit") else uni
        for period, span in (("train", train), ("test", test), ("full", weeks)):
            with contextlib.redirect_stdout(io.StringIO()), tempfile.TemporaryDirectory() as tmp:
                sim.ROOT = Path(tmp)
                s = sim.run(name, {}, 100000.0, span[0], span, prices, u, pol)
                w = json.loads((Path(tmp) / "evidence" / f"simulation_{name}.json").read_text())["weeks"]
                sim.ROOT = ROOT
            out[period][name] = stats(s, w)
            print(f"RESULT {period:5} {name:16} " + json.dumps({k: out[period][name][k] for k in ("cagr_pct", "bench_cagr_pct", "excess_pct_per_year", "t_stat", "max_drawdown_pct", "bench_max_drawdown_pct", "ann_vol_pct", "turnover_per_year_pct", "years_beating_benchmark")}), flush=True)
    ok = {n: r for n, r in out["train"].items() if not n.endswith("posthoc") and r["max_drawdown_pct"] >= r["bench_max_drawdown_pct"] - DD_TOLERANCE_PTS}
    chosen = max(ok, key=lambda n: ok[n]["excess_pct_per_year"]) if ok else None
    out["chosen_on_train"] = chosen
    print(f"CHOSEN_ON_TRAIN {chosen}")
    (ROOT / "evidence").mkdir(exist_ok=True)
    (ROOT / "evidence" / f"research_rules_{date.today():%Y%m%d}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
