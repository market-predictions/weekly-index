# OUTCOME — weekly-index (wekelijks rapport, wereldwijde aandelenindices)

**Doel:** elke donderdag vóór 08:00 (NL-tijd) een correct, helder NL/EN-rapport over een regelgebaseerde
modelportefeuille op wereldwijde aandelenindices, via Europese UCITS-indexfondsen in euro, bij de lezers.

**Klaar als** (automatisch getoetst):
- de wekelijkse run is geslaagd en het rapport verzonden, of de eigenaar kreeg een waarschuwing (`index-weekly.yml`);
- waarde = posities × koers + kas, tot op de cent, voor elke week in de historie (`acceptance.yml`);
- het rapport is maximaal 4 pagina's, zonder interne termen, en elk getal in de tekst staat in de berekende feiten (`acceptance.yml`);
- de regels houden zich aan de limieten van `v2/policy.yml`, en alleen geverifieerde UCITS-indexfondsen worden gehouden (`acceptance.yml`);
- geen marktinformatie ouder dan 10 dagen; geen hard gecodeerde markt- of beleidsteksten.

**Alleen met akkoord van de eigenaar:** naar lezers versturen (`v2/delivery.yml` → `live`) · ontvangers wijzigen ·
beleggingsregels of benchmark wijzigen (`v2/policy.yml`) · fondsen toevoegen aan of verwijderen uit het universum.

**Status:** zie de laatste run van *Weekly Index Review* (`index-weekly.yml`).

## Besluiten
- 2026-12-30 — Verhalen van de week (alleen informatie; eigenaar: "goede lengte en toon, laten we beginnen met 3, voor alle vier, maar kijk goed naar de differentiatie"). Max. 3 korte verhalen bij de Kansenradar; hoek voor dit rapport: relatief rendement van regio's, landen en stijlen tegen de wereldindex. Status door code (nieuw/sterker/zwakker/afgesloten), dossier in `v2/state/stories.json`, geschreven door Sonnet nadat de kansen vastliggen (geen extra Opus-aanroep, geen terugkoppeling naar de radar). Proef op echte data: `v2/evidence/story_probe_20261223/`.
- 2026-12-17 — Kansenradar ingebouwd (alleen informatie; eigenaar: "Bouw hem alvast ... in alle 4"). Eigen verhaal voor Index: relatieve macro tussen regio's en stijlen, valuta tegen de euro, regime = risicobereidheid × dollarcyclus. Elke week een kans per tracker (4 weken, tegen VWCE) en max. 2 theses; vooraf vastgelegd in `v2/thesis.yml`, eerste oordeel na 52 weken.
- 2026-12-14 — Herbouw op v2 van `weekly-etf-eu`. Index "kopen" = UCITS-indexfonds in EUR (Xetra/Euronext Amsterdam); geen futures/CFD's, geen hefboom, geen short.
- 2026-12-14 — Onderscheid met ETF EU: 100% aandelen; kern VWCE, satellieten roteren over landen, regio's en stijlen (max. één per land/regio/stijl); geen thema's of obligaties. Defensief: geldmarktfonds (XEON).
- 2026-12-14 — Benchmark 100% VWCE (FTSE All-World). Positionering: meedoen met de wereldmarkt, grote verliezen beperken; geen alfa-belofte.
- 2026-12-14 — Nieuwe start met €100.000 op de slotkoers van woensdag 9 december 2026; oude US-ETF-historie niet voortgezet.
- 2026-12-14 — AEX-optiespoor gestopt. Oude opzet (FX-kopie, AEX-opties, oude indexpijplijn) staat ongewijzigd in branch `archive/v1-pre-outcome-model-2026-12-14`.
- 2026-12-14 — Donderdag vóór 08:00, NL + EN, proefperiode: alleen naar de eigenaar (`trial`).
- 2026-11-15 — Overgestapt op het outcome-first model (control-plane).
