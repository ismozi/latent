# Latent · Market research

A single-user local research system for public filings and relative-value experiments. It runs without paid inference, model credentials or a broker. Only simulations are supported. The first run includes a dated research snapshot, strategy reports and a local fitted model. Every general-market forecast is experimental. No family cleared all the historical gates.

## Contract lab

Open [Contract lab](http://127.0.0.1:3001/contracts) to inspect SEC clauses, search for exceptions, evaluate conditional payments and test your own language. See [the research notes](CONTRACTS.md) for the local model, scope, test results and deployment details.

## Run

Use Python 3.12 in the extracted radar folder. On macOS or Linux use the following commands.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest test_radar test_engine test_contracts
python3 app.py
```

On Windows PowerShell use the following.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m unittest test_radar test_engine test_contracts
.venv\Scripts\python.exe app.py
```

Open [the local app](http://127.0.0.1:3001/). Keep it on loopback or behind an authenticated gateway. Run one server per workspace. Set RADAR_SEC_AGENT to your identifying name and contact email for SEC requests. Only use data sources in accordance with their terms. The app depends on public endpoints that can change, impose restrictions or stop responding. Check licensing before any commercial use. This package is the standalone research desk. The hosted application also has the earlier experimental labs.

## How to use it

1. Start with **Strategy lab**. Compare development, validation and later test results. Change annual capital costs, borrow costs and per-fill friction. These change a scenario only. The original test remains fixed.
2. **Markets** ranks 19 relationships. Each sparkline shows the distance of the latest spread from its preceding window in standard deviations. The quantitative model uses a 26-feature vector and 96 fitted trees. Positive forecasts mean it expects the first security to outperform the second over five sessions. These forecasts are gross basis points. A high score cannot establish mispricing.
3. **Discovery** scans an additional 509 pairings of tradable instruments. It measures correlation stability and spread behavior, then nominates up to six pairs. NAVs are excluded from trading. These pairs can share market factors. The log limits simultaneous discovery observations sharing a symbol.
4. **Filings** retrieves SEC evidence on mergers, spin-offs, rights and fund tenders. Read the source and inspect the assumptions. The cash merger reader uses restrictive pattern matching. Three specific filings have manually checked stock conversion terms. Unsupported terms require manual input. The scenarios cannot verify a pending deal, tax treatment, eligibility, deliverability, approval, distribution timing, hedging or the chance of closing. Some entries describe past transactions.
5. **Forward log** observes later prices for triggered hypotheses. It records the signal date separately from the registration date. Entry is the first available opening on a later UTC date, so it can skip a session. The record is evaluated after 2 to 20 trading sessions. Each observation assumes $1,000 per leg and the base research costs. Duplicate signals from separate models are retained as distinct tests and can overlap. Never sum these experiments into a portfolio return.
6. **Tender radar** contains a separate, capital-constrained simulation with explicit tickets, cancellation and manual outcome recording. See [the tender guide](TENDERS.md). Automatic tender orders default to off. Changes to this screen's settings do not affect the general model evaluation.

The forward ledger does not auto-promote a model. Real-money execution, delegating voting rights, tendering shares, external alerts and submitting corporate-action elections are outside this system.

## Operation and evidence

While the process is running, two loops check their respective data every six hours. Cloud sleep interrupts checks. Market research tries again after 30 minutes on a failed run and throttles manual requests to one per five minutes. The tender scanner uses its own retry intervals. Market prices include completed UTC days only. No intraday or executable quotes are available. Refresh duration depends on the public data feeds. A failed price refresh preserves the prior report with a warning. A partial SEC refresh reports individual search failures. Use the activity and timestamp fields before reading any figures.

The research cache defaults to cache/ and can be changed with LATENT_RESEARCH_DIR. It contains the latest report, raw price files, cached public document text and journal.jsonl, an append-only record of scan observations. Tender state is held separately in state.json. Back up both with the server stopped. The included launch snapshot is an export from the first run and does not initialize a new user's paper book. No raw feed archive or local credentials are distributed.

The interface can be exercised with python3 browser_check.py after installing Python Playwright and Chromium and starting the server. This check expects the dated cases in the original snapshot. Live feeds can change the sample. The hosted source download points at a prepacked ZIP. On a local install you already have its contents.

## Implementation

- research.py defines the universe, data contract, costs, parameter search, split boundaries and replay.
- learner.py fits the local extra-trees regressor. forest.json.gz contains numeric decision trees. Live predictions use those trees without executing generated code.
- discover.py nominates additional relationships without consulting later trade returns.
- events.py and feed.py read SEC and market data. Only excerpts are displayed. No filing text can issue a broker instruction.
- engine.py runs the recurring scan and weekly rule reselection, maintains the observation ledger and saves reports.
- core.py and app.py maintain the tender simulator and serve the interface.
- [Research notes](RESEARCH.md) document the first measurements and limitations.

For archive reproduction, work in a copy. With the 41 Yahoo chart responses covering December 2021 through December 18, 2026 in a directory named prices, run python3 research.py prices followed by python3 learner.py prices. They replace models.json and forest.json.gz. Do not restart between the two commands. research.load creates the original filename format during live refresh. Data revisions and rolling windows can prevent exact reproduction. discover.run takes the loaded data, the exclusive selection cutoff and an optional evaluation period. The original scores and individual test trades are included. Never overwrite a live ledger when retraining.
