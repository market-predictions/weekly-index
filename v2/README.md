# Weekly Index Review — v2

A weekly, rules-based model portfolio on world equity indices, held through European
UCITS index ETFs in euro, published as a 4-page report in Dutch and English. Goal and
definition of done: `../OUTCOME.md`; working rules for AI assistants: `../AGENTS.md`.

The code is a copy of `market-predictions/weekly-etf-eu` v2. Differences: an
equity-only core (the engine's bond core is optional), no inflation rule, an index
universe, an opening script instead of a backfill, and report texts.

**Design rule:** code computes and decides; the AI only writes commentary, and
every number in that commentary must already exist in the computed facts.

**Kansenradar** (`thesis.py` + `thesis.yml`, information only, never changes a decision): Claude (Opus, owner's
subscription, 2 calls a week, no fallback model) writes a world view, gives every tracker a chance to beat VWCE over
4 weeks, and proposes at most 2 theses; a red team that is not told the analyst's chance argues against each.
Everything is logged in `state/theses.json`, `thesis_scores.csv`, `thesis_log.csv`, `thesis_shadow.csv` and scored
against momentum (pre-registered in `thesis.yml`). `thesis.py` is the same file in weekly-etf and weekly-fx; what
differs per report is in `thesis.yml`. Full reasoning: English PDF attached to the mail.

## The weekly cycle

`.github/workflows/index-weekly.yml` runs every **Thursday 01:17 UTC** (backup 04:47 UTC)
on **Wednesday's** closing prices (`python -m v2.run_weekly`):

1. **Prices** – daily EUR closes for the universe (Yahoo) → `state/prices.csv`.
2. **Cross-check** – every held position against Alpha Vantage. Missing price or
   >1% disagreement **blocks** the run. Verifier missing → flagged, run continues.
3. **Decide** – rank the universe, apply `policy.yml`, produce trades with reasons.
4. **Save state** – `state/portfolio.json`, `trades.csv`, `valuations.csv`, `history.csv`.
5. **Report** – facts → Kansenradar (`thesis.py`, information only) → commentary (AI or fixed fallback) → PDF ×2 → checks.
6. **Deliver** – per `delivery.yml` (`off` / `trial` / `live`).
7. **Commit** – state and report are committed **only if every step succeeded**.
   A failed run leaves the saved state untouched, alerts the owner, and can simply
   be rerun. A second run for the same week does nothing (so the backup schedule is safe).

Rehearsal (Actions → *Weekly Index Review* → *Run workflow*, rehearsal on): replays
the latest saved week on a scratch copy, sends the email to the owner only, and never
touches the saved state. It needs a saved week without trades.

## Portfolio design (decided 2026-12-14)

- **Instruments:** UCITS index ETFs with a EUR line on Xetra or Euronext Amsterdam, so a
  Dutch private investor can buy them. No futures, CFDs, leverage, short or inverse products.
- **Core:** VWCE (FTSE All-World), 40–60% (57% in normal markets).
- **Satellites:** 5 slots of ~8% (3 when defensive), chosen weekly from the scan of
  country, region and style indices; at most one per country, region or style (tags in `universe.yml`).
- **Defensive switch:** when world equity is below its 200-day average and fewer than 40% of the
  indices are in an uptrend, 3 satellites; the unfilled budget goes to XEON (money market).
- **Benchmark:** 100% VWCE. The aim is to keep up with the world market while limiting large
  losses; the report must not claim or imply outperformance.
- **Start:** €100,000 invested at the close of Wednesday 9 December 2026 (`start.py`), with the
  normal rules except that the opening week may invest all cash at once.

## Files

| File | Role |
|---|---|
| `universe.yml` | Every index fund the scan may rank (ISIN, EUR line, tags, verification status) |
| `policy.yml` | The investment rules and the benchmark |
| `delivery.yml` | `off` / `trial` (owner only) / `live` (readers) |
| `sources.py` | Price sources (Yahoo primary, Alpha Vantage cross-check) |
| `market.py` | Refresh `state/prices.csv` |
| `engine.py` | `scan()` ranking and `decide()` trades — pure functions, no network |
| `macro.py` | ECB, New York Fed, Eurostat indicators with dates and staleness flags |
| `facts.py` | Every number the report may state, incl. attribution vs the benchmark |
| `narrate.py` | AI commentary + number check; deterministic fallback text |
| `render.py` | HTML/PDF layout and layout checks |
| `mailer.py` | Email (addresses only from secrets; repo and logs are public) |
| `run_weekly.py` | The weekly cycle above |
| `acceptance.py` | Checks against `OUTCOME.md` (run on every PR: `python -m v2.acceptance`) |
| `start.py`, `simulate.py`, `probe.py` | One-off opening, historical test from cash, source probe |
| `research.py` | Train/test comparison of rule variants (2017–2021 / 2022–2026, MSCI World proxy); result in `evidence/research_rules_*.json` |

## Secrets

| Secret | Use |
|---|---|
| `ALPHA_VANTAGE_API_KEY` | Cross-check of held positions |
| `MRKT_RPRTS_SMTP_HOST/PORT/USER/PASS`, `MRKT_RPRTS_MAIL_FROM` | Sending |
| `MRKT_RPRTS_MAIL_TO`, `MRKT_RPRTS_MAIL_TO_NL` | Readers (live mode) |
| `V2_TRIAL_TO` (optional) | Owner address for trial emails and alerts; falls back to `MRKT_RPRTS_MAIL_FROM` |
| `CLAUDE_CODE_OAUTH_TOKEN` (optional) | AI commentary via the owner's Claude subscription (`claude setup-token`, no API credits); without it the fallback text is used |

## Operating

- **Go live:** set `mode: live` in `delivery.yml` (one commit, owner only).
- **Change a rule:** edit `policy.yml`, run `python -m v2.simulate` (set `V2_SIM_YEARS=11` for the
  longest history) and compare `evidence/simulation_*` before committing.
- **Add a fund:** add it to `universe.yml` with `status: to_verify`, run `python -m v2.probe`, then set
  `status: verified` if the EUR line and name match.
- **A run failed:** read the alert's log link. `RUN_BLOCKED` lines say why. Fix, then rerun manually with rehearsal off.

## Research of 2026-12-14

Five rule variants fixed in advance (more satellite weight, fewer and larger satellites, 12-1 momentum),
plus one post-hoc variant without the one-per-region limit. Chosen on the training period: the current
rules. No variant beat the benchmark in a way that holds up: all trail MSCI World by 1–3 points a year
over 2017–2026; more concentration adds volatility and turnover, not return. Details:
`evidence/research_rules_20261214.json`.

## Known limits

- Price returns only: distributions of distributing funds (IAEX, XSMI, IQQB) are not added back.
- Yahoo history has level breaks (the four MSCI World factor lines before 2017-06-05) and one-day spikes
  (e.g. 2025-10-24 on IJPA, IQQ0, DBX5, DBX8, XDUK); `research.py` drops the former.
- Yahoo is an unofficial source and Alpha Vantage likely shares its exchange feed;
  the cross-check catches wrong symbols and dates, not a shared bad print.
- The number check proves every number exists in the facts, not that it is attached to the right item.
- The historical test starts mid-2020 (VWCE needs 12 months of history) and uses a universe
  chosen in December 2026 (hindsight bias). It is not a track record.
