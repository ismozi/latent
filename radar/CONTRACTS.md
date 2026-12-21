# Contract lab

The lab reads public filings and tests how a condition changes an economic outcome. A match means a claim deserves review. It does not establish a profitable transaction, an available security or eligibility. All calculations are simulations. There is no broker connection. The separate tender simulator never consumes these hypotheses.

## Run and review

Follow README.md and open /contracts on the standalone server or /radar/contracts on the combined server. The packaged snapshot includes 30 primary filings, 63 related documents, 33 groups of ranked passages and seven worked rule checks. The first pass used 22 corporate-action filings. A second pass added eight material agreements and other exhibits. Repeated clauses can appear across documents. These are sampled filings, not independent trades.

- **Rule checks** displays executable comparisons with evidence. Expand the rule editor to inspect or change the math. Re-run after edits and save the memo as JSON. Inputs and arithmetic outputs are distinct from a broker quote.
- **Open search** shows less common language, numeric conditions, exceptions and passages connected by terminology. Use a lead in a new analysis to request another proposal. Start with who receives what, which assets are available, the time window, the counterparty and what would invalidate a claim.
- **My tests** holds pasted inputs in the current tab. Paste up to four excerpts from one transaction with a line containing three hyphens between them. Reconcile priority manually when terms disagree. Private excerpts go to this server. Private model results are held briefly in process memory until eviction or restart. The app never sends excerpts to an inference API.
- **Model audit** contains 28 exploratory Qwen3 attempts from two prompt versions, including failures. Twenty-two used ranked excerpts and six used selected inputs. Twenty-four attempts failed a numeric, syntax, comparison or control check. Three more yielded arithmetic of uncertain relevance. A single pricing formula matched 64 sampled controls. Another attempt on that issuer failed. These examples guided development and include repeat issuers. They cannot measure future accuracy or profitability.

## What changed a decision

**RXO** was the most consequential correction. The December 10 proxy and the agreement filed October 5 contain the stock fallback in §3.2(a)(i)(A). When cash is oversubscribed, the holder's cash-election count is multiplied by a fraction and rounded down. Remaining cash elections convert to the stock consideration. The old desk interpolated between cash and the standard mix.

At the December 18 marks of $29.40 for RXO and $143.14 for CHRW, a hypothetical 60% fill and $0.15 total cost per RXO share give one share a $28.513488 stock-equivalent mark and a $1.036512 loss. Five shares yield three cash allocations and two stock allocations, worth $0.026976 above the assumed cost in total. At 57% only two get cash. This is sensitivity to assumptions, not a trade. Check aggregate elections and dissenters, broker and record-holder aggregation, fractional cash settlement under §3.1(d), the final price observation, borrow, taxes, financing, eligibility and deal failure.

**AXM** surfaced in the general passage ranking. A model reconstructed the quotient but omitted the activation condition. At $51.27 it predicted negative shares. The guarded calculation produces zero. The illustration assumes a one-for-one distribution and a specific warrantholder. Public buyers do not acquire the same contractual right.

**UWMC** uses a pricing floor. The formula changes branch at roughly $2.35294. The $1.59 close is an illustration only. The actual contract uses an averaging window. A subsequent 8-K reports a final $2 price. This is consistent with the floor, not an independent forecast of VWAP. **CLM** and **CRF** are draft registrations with blank dates. Rounding rights up can permit an extra subscription at 104% of NAV. It does not create a free share. **KLXE** rounds exercised units down and **RENT** illustrates a due-bill exception.

## How discovery works

The market worker attempts a refresh every six hours while the server is running. Sleep and network failures can interrupt the cycle. The desk's Run scan button requests an earlier refresh. The contract worker starts after corporate-action retrieval and runs independently of subsequent price and forecast calculations. Reload the lab to see updates. A new scan can change coverage. The included snapshot remains in contract_examples.json.

1. The existing SEC reader samples corporate actions. An additional weekly lookback searches the first page of 8-K filings containing “shall” and samples at most eight distinct additional issuers with Exhibits 2, 4 or 10. The number and type of results depend on public endpoint ordering.
2. The reader ranks numeric sentences up to 850 characters in the first two million characters by vocabulary rarity and wording around exceptions, amounts and thresholds. It groups up to three passages with shared terms. It samples up to seven nearby filings per selected issuer in a window extending 120 days back and 90 days forward. Earlier filings may enter a joint hypothesis. Later notices are separated for corroboration and amendment review. Date and issuer alone cannot establish governing terms. Download failures, duplicates, unrecognized exhibits and missed amendments are possible. Offsets refer to normalized text.
3. A local model can propose expressions without a fixed list of mechanisms. Up to four uncached prompts run per refresh. Separate parsers handle specific clause families and a recursive grammar for nested arithmetic. Authored checks include cases developed after inspecting filings. Model-only proposals never become verified automatically. Neither path guarantees a complete legal interpretation.
4. The interpreter accepts numbers, q, x, arithmetic, min, max, floor, ceil, abs and simple conditional comparisons. It interprets a restricted syntax tree with rational arithmetic. It never executes generated code. Model constants must occur in the evidence or be zero or one. The system rejects proposals without a numerical counterexample on its initial grid. Independent controls can expose disagreements near breakpoints. Matching constants does not prove correct units or applicability.
5. Each interactive comparison sweeps 1,000 quantities at fixed x and 200 values of x at fixed quantity. The chart displays the first 200 quantities. These are two one-dimensional sweeps. Slopes and extrema are sampled. A relative difference is not a cash profit. The paper calculation for RXO also stresses allocation three percentage points lower. The timing control for RENT uses 0 and 1 for the two branches.

## Optional CPU inference

The hosted preview has a local model. The download includes code and archived results. Model weights, dependencies, live caches and personal trading state are excluded. For the same model on a supported desktop, use Node 24 and Python 3.12. Run these commands from the extracted radar directory after installing the Python requirements.

```sh
npm ci --prefix local --ignore-scripts --no-audit --no-fund
curl -fL 'https://huggingface.co/bartowski/Qwen_Qwen3-1.7B-GGUF/resolve/main/Qwen_Qwen3-1.7B-Q4_K_M.gguf' -o local/qwen.gguf
export CONTRACT_MODEL="$PWD/local/qwen.gguf"
export CONTRACT_NODE="$(command -v node)"
python3 app.py
```

The tested GGUF has SHA-256 digest `72c5c3cb38fa32d5256e2fe30d03e7a64c6c79e668ad84057e3bd66e250b24fb`. Inference uses node-llama-cpp, two CPU threads and a 4,096-token context. A slow machine can hit the 195-second timeout. Without the optional model, passage search, deterministic rule checks and manual calculations still work. Configure RADAR_SEC_AGENT with your name and contact email before making SEC requests.

Run `python3 -m unittest test_contracts test_radar test_engine` for offline checks. With a running server, Playwright and Chromium installed at /usr/bin/chromium, browser_contracts.py and browser_check.py test the snapshot UI. Set DESK_URL to the desk URL ending in a slash for a mounted server.
