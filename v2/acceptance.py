"""Acceptance: does the product meet OUTCOME.md? Offline, deterministic, a few minutes.

Each check names the concrete failure it prevents. Run: python -m v2.acceptance
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import tempfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
failures: list[str] = []


def check(ok: bool, what: str) -> None:
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


def history_reconciles() -> None:
    """Prevents: a report whose portfolio value does not equal its holdings plus cash."""
    hist = list(csv.DictReader((ROOT / "state" / "history.csv").open()))
    vals = defaultdict(float)
    for v in csv.DictReader((ROOT / "state" / "valuations.csv").open()):
        vals[v["date"]] += round(float(v["shares"]) * float(v["close"]), 2)
    bad = [h["date"] for h in hist if abs(float(h["cash_eur"]) + vals[h["date"]] - float(h["nav_eur"])) > 0.02]
    check(not bad, f"every saved week reconciles to the cent ({len(hist)} weeks){' — off: ' + ', '.join(bad) if bad else ''}")


def report_renders() -> None:
    """Prevents: a broken, too long or internally-worded report; invented numbers in the text."""
    from v2 import narrate as N
    from v2 import render as R
    from v2.facts import build
    d = json.loads((ROOT / "state" / "portfolio.json").read_text())["as_of"]
    facts = full_theses(full_macro(build(d, with_macro=False)))
    commentary = N.narrate(facts)  # fallback text without a key; raises if it fails the number check
    check(commentary["source"]["nl"] in ("fallback",) or commentary["source"]["nl"].startswith("ai:"), "commentary produced (NL)")
    over = [p for lang in ("nl", "en") for p in N.length_problems(commentary[lang])]
    check(not over, f"commentary within the length budget the page test assumes{' — ' + '; '.join(over) if over else ''}")
    with tempfile.TemporaryDirectory() as tmp:
        res = R.render(facts, commentary, Path(tmp))
    for lang, r in res.items():
        check(r["pages"] <= 4 and not r["problems"], f"report {lang.upper()} ≤ 4 pages, no layout problems ({r['pages']} pages{'; ' + '; '.join(r['problems']) if r['problems'] else ''})")
    wf, wc = worst_week(facts, commentary)
    with tempfile.TemporaryDirectory() as tmp:
        res = R.render(wf, wc, Path(tmp))
    for lang, r in res.items():
        check(r["pages"] <= 5 and not r["problems"], f"busiest plausible week, report {lang.upper()} ≤ 5 pages ({r['pages']} pages{'; ' + '; '.join(r['problems']) if r['problems'] else ''})")


def worst_week(facts: dict, commentary: dict) -> tuple[dict, dict]:
    """The busiest week the rules allow, on top of the current state.

    Prevents: a report that only fits in a quiet week (ETF US failed this way on 26-11 and Index on 17-12:
    the plain render sees only the current week). Sizes: 12 trades (2 fund changes plus a resize of every
    other holding), 5 deferred changes, and commentary at the longest length narrate accepts (narrate.LIMITS).
    """
    import copy
    f, c = copy.deepcopy(facts), copy.deepcopy(commentary)
    pos = f["positions"] or [{"id": "VWCE", "name": "Vanguard FTSE All-World UCITS ETF"}]
    long_why = "Weight 21.0% against target 8.0%, resized because the difference is larger than the band of 2 percentage points."
    f["trades"] = [{"side": "sell" if k % 2 else "buy", "id": pos[k % len(pos)]["id"], "name": pos[k % len(pos)]["name"], "amount_eur": 12345,
                    "kind": "resize", "why": "resize", "detail": long_why} for k in range(12)]
    f["deferred"] = [{"id": pos[k % len(pos)]["id"], "name": pos[k % len(pos)]["name"], "kind": "exit" if k % 2 else "entry"} for k in range(5)]
    from v2.narrate import LIMITS
    filler = ("De portefeuille daalde deze week licht terwijl de benchmark steeg, vooral door de zwakke satellieten in "
              "Japan en opkomende markten; de kern van wereldwijde aandelen hield goed stand.").split()
    words = lambda n: " ".join((filler * 5)[:n])
    for lang in ("en", "nl"):
        s = c[lang]
        s["headline"] = words(LIMITS["headline"])
        for k in ("what_happened", "why", "what_we_do", "markets"):
            s[k] = words(LIMITS[k])
        s["watch"] = [words(LIMITS["watch_item"])] * LIMITS["watch_items"]
        s["trades"] = [{"id": tr["id"], "text": words(LIMITS["trade"])} for tr in f["trades"]]
    return f, c


def full_macro(facts: dict) -> dict:
    """The offline check has no macro data; the live report has a row per series. Fill them so the page count is honest."""
    from v2 import macro as M
    facts["macro"] = {sid: {"label_en": en, "label_nl": nl, "unit": unit, "source": src, "series": key, "available": True, "stale": False,
                            "date": facts["report_date"], "value": 3.1234, "value_1m_ago": 3.0123, "value_1y_ago": 2.9012, "value_3m_ago": 3.0}
                      for sid, (src, key, en, nl, unit, _age) in M.SERIES.items()}
    return facts


def full_theses(facts: dict) -> dict:
    """The Kansenradar at its fullest is a normal week once it runs: every row, the longest titles, a full world view."""
    from v2 import thesis as TH
    ids = [r["id"] for r in facts["scan_top10"]] or ["SXR8", "EUNK", "IJPA"]
    facts["theses"] = TH.fullest(TH.config(), ids, facts["report_date"])
    from v2 import stories as S  # stories of the week at their longest, three of them
    facts["stories"] = S.fullest(S.config())
    return facts


def radar() -> None:
    """Prevents: an ungrounded or anchored thesis, a broken score, or a reasoning attachment that does not render."""
    from v2 import render as R
    from v2 import thesis as TH
    uni = [i for i in yaml.safe_load((ROOT / "universe.yml").read_text())["instruments"] if i.get("sleeve") == "satellite" and i.get("status") == "verified"]
    for ok, what in TH.acceptance_checks(TH.config(), [i["id"] for i in uni], held=uni[0]["id"]):
        check(ok, what)
    f = full_theses({"report_date": "2026-12-16", "scan_top10": [{"id": i["id"]} for i in uni[:10]]})
    with tempfile.TemporaryDirectory() as tmp:
        res = R.render_cards(f, Path(tmp))
        check(bool(res) and res["en"].exists() and res["en"].stat().st_size > 5000, "radar: the English reasoning attachment renders")


def rules_hold() -> None:
    """Prevents: a rule change that silently breaks the agreed limits."""
    from v2 import simulate as sim
    from v2.engine import Prices
    pol = yaml.safe_load((ROOT / "policy.yml").read_text())
    uni = [i for i in yaml.safe_load((ROOT / "universe.yml").read_text())["instruments"] if i.get("status") == "verified"]
    prices = Prices(list(csv.DictReader((ROOT / "state" / "prices.csv").open())))
    port = json.loads((ROOT / "state" / "portfolio.json").read_text())
    first = date.fromisoformat(prices.dates[pol["trend_reference"]][0]) + timedelta(days=400)
    weeks = sim.wednesdays(first, date.fromisoformat(port["as_of"]))
    with contextlib.redirect_stdout(io.StringIO()), tempfile.TemporaryDirectory() as tmp:
        sim.ROOT = Path(tmp)
        s = sim.run("acceptance", {}, float(pol["opening"]["start_cash_eur"]), weeks[0], weeks, prices, uni, pol)
        sim.ROOT = ROOT
    rc = s["rule_checks"]
    check(rc["max_changes_in_a_week"] <= pol["turnover"]["max_instrument_changes_per_week"],
          f"at most {pol['turnover']['max_instrument_changes_per_week']} fund changes a week after the opening week: max {rc['max_changes_in_a_week']}")
    check(rc["max_satellite_weight_pct"] <= pol["satellites"]["max_weight_each"] * 100 + 0.5, f"satellite weight ≤ {pol['satellites']['max_weight_each']:.0%}: max {rc['max_satellite_weight_pct']}%")
    check(rc["max_satellites_held"] <= pol["satellites"]["count"]["risk_on"] + 1, f"satellites held ≤ {pol['satellites']['count']['risk_on']} (+1 in transition): max {rc['max_satellites_held']}")
    held = {p["id"] for p in port["positions"]}
    allowed = {i["id"] for i in uni if i["sleeve"] in ("core", "satellite", "defensive")}
    check(held <= allowed, f"only verified UCITS index trackers held{' — not allowed: ' + ', '.join(sorted(held - allowed)) if held - allowed else ''}")


def fresh_state() -> None:
    """Prevents: a report built on a portfolio that stopped being updated (the old 'frozen since August' failure)."""
    port = json.loads((ROOT / "state" / "portfolio.json").read_text())
    age = (date.today() - date.fromisoformat(port["as_of"])).days
    check(age <= 15, f"saved portfolio is at most 15 days old ({age} days)")


def size_budget() -> None:
    """Prevents: the document and workflow growth that buried v1 (577 control documents, 58 workflows)."""
    docs = [p for p in REPO.rglob("*.md") if ".git" not in p.parts and "evidence" not in p.parts]
    flows = list((REPO / ".github" / "workflows").glob("*.yml"))
    check(len(docs) <= 5, f"≤ 5 documentation files ({len(docs)}: {', '.join(sorted(str(p.relative_to(REPO)) for p in docs))})")
    check(len(flows) <= 5, f"≤ 5 workflows ({len(flows)})")



def stories_rules() -> None:
    """Stories of the week (v2/stories.py): status by code, no invented numbers or sources, no anchoring of the radar."""
    from v2 import stories as S
    for ok, what in S.acceptance_checks():
        check(ok, "stories: " + what)

def main() -> None:
    for step in (history_reconciles, fresh_state, rules_hold, radar, report_renders, size_budget, stories_rules):
        try:
            step()
        except Exception as exc:  # a crashing check is a failing check
            check(False, f"{step.__name__} crashed: {type(exc).__name__}: {exc}")
    print(f"\nACCEPTANCE {'OK' if not failures else 'FAILED'} ({len(failures)} failing)")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
