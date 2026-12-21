# Tender radar

This is a USD paper-trading research tool. The only supported strategy is US issuer tender offers that may give priority to holders of fewer than 100 shares. There is no broker integration, investment advice, payment or order submission.

## Run locally

Use Python 3.12. From the unpacked radar folder run the following.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 test_radar.py
python3 app.py
```

On Windows use py -3.12 to create the environment and .venv\Scripts\python.exe for each Python command. Visit [the local radar](http://127.0.0.1:3001/). Keep the single-user app private. State is stored in state.json. Run only one process per state file. The source download inside the hosted version is the same package. Set RADAR_SEC_AGENT to an identifying name and contact email for SEC requests. Use data sources in line with their terms. Public endpoints may change or restrict access.

## What it does

* Every six hours while awake, the server searches the previous 65 days of EDGAR SC TO-I documents for odd-lot language and looks for SC TO-I/A amendments by issuer. It retries failed scans after 15 minutes. It parses common wording for price floors, expiration and prior ownership. Only simple single-symbol issuers and supported English-language filings are covered. The search can miss unusual language or structures. An amendment at the issuer level can also block an unrelated offer.
* It uses Yahoo Finance daily USD OHLC data, excluding the current UTC day. It rejects stale quotes over four calendar days old, quotes from the filing day or earlier, possible ownership cutoffs, amendments, missing inputs and offers with fewer than seven calendar days remaining. The data are delayed, not executable quotes. Always review the security, currency, all filings, aggregate beneficial ownership, certification, tender of all shares, settlement, broker eligibility and cutoff. A detected price difference is conditional on completion and full acceptance. Taxes, FX, changes, partial fills, dividends and real order-book liquidity are outside the model.
* Default settings assume 99 shares, $25 per tender, 10 basis points of entry costs, 5% annual simple financing through five days past expiration, and $2,500 of paper buying power. Net equals the minimum issuer proceeds less entry cost, fee and financing. A cancellation scenario assumes a 10% decline with the same costs. This is an illustration, not a maximum loss. No probability of success is assumed.
* Export review saves a JSON research packet. Queue paper order freezes the current settings and price ceiling. Turn on automatic simulation under Settings for new scans. One active ticket per symbol and one attempt per quote date per offer. Reserved funds include the purchase at the limit, entry friction and fee. A later UTC session must open at or below the limit. The order expires if no fill is observed within five calendar days. The first observed later opening is a proxy and data gaps may affect it. A changed offer or missing data requires review. The Book records a hypothetical position. Use the manual exit field for an actual published price or a specified stress scenario. Entering a value records a simulated result and frees the paper budget. No automatic exit or corporate-action instruction goes to a broker.
* The seven historical cases use hand-reviewed SEC terms, links to issuer outcomes and archived daily prices. The ten-session rule was explored after seeing those cases. Each hypothetical position is tested independently. The final settlement price only enters after the simulated fill. Results include financing through five days after the final announcement. No claim of a repeatable advantage or realized profit.

The scanner can be used on demand with Scan now. Check Activity for failures. The included sample is dated and stale data is blocked. The historical comparison and current watchlist are separate.
