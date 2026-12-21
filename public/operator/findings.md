# Latent operator experiments

Evidence collected December 20, 2026. All amounts are US dollars except the compression prize. No model endpoint is required. No purchase, trade, publication, prize entry or sale was made.

The ranking reflects what I would spend another week testing. I favored a repeatable advantage with limited downside and a credible way for the operator to collect revenue. No experiment demonstrated repeatable income.

| Rank | Mechanism | Best evidence | Decision |
|---|---|---|---|
| 1 | Sell an original downloadable puzzle game | A separate checker validated 960 levels in 20 additional editions | Test one edition with real buyers before generating more |
| 2 | Use small-holder priority in issuer tenders | Zero first-session entries in seven completed offers. One exploratory entry earned a simulated $15.06 | Keep it on paper |
| 3 | Solve the Hutter compression prize | The verified archive was 2.54 times the size budget | Stop this particular search |

## 1. Make the solver design the game

Twinwake gives two probes one shared command. A wall can stop just one probe. In later levels the second probe also reverses horizontal directions. Each state contains the positions of both probes. A breadth-first search counts shortest routes to every reachable state. Only then does the generator choose the two goals. This turns the cost of checking a proposed puzzle into a search for many designs at once.

For edition 60342, 75 of 672 maze pairs were connected. Randomly placing a goal in each maze met the desired length and unique-shortest-path conditions in 3 of 75 cases. Searching all reachable goal pairs found matches on 48 of the same 75 boards. The advantage is yield per board. Exhaustive search does more work than drawing one random pair. It does not establish a speed advantage over every alternative generator.

Twenty additional seeds, 1000 through 1019, produced 1,791 connected pairs. The corresponding results were 963 versus 35. Three more candidates failed checks for interesting movement or repeated routes. An independent, layer-by-layer search verified the minimum input count and a single shortest input sequence on all 960 retained levels. Difficulty by move count is a proxy. Only humans can tell us whether it is fun.

**The biggest risk is discovery.** I used [Steam's US search](https://store.steampowered.com/search/?tags=1664%2C4094%2C6129&category1=998&sort_by=Released_DESC) to find games tagged Puzzle, Minimalist and Logic, released in June 2026, with a positive list price at or below $4.99. Of 21 matches, 9 had no visible user reviews and the median was 1. The high was 12. The search returned games visible in that region on the observation date. Tags, availability and review filters can change. Counts from the store's All Reviews section are neither sales figures nor a prediction of demand for a browser game.

For comparison, the existing titles [Hook](https://store.steampowered.com/app/367580/) and [klocki](https://store.steampowered.com/app/499440/) each listed at $2.99 with thousands of English reviews. Treating those as typical would overstate the evidence.

**Next test.** Offer one completed edition as a paid download with a short playable sample, subject to the chosen storefront's rules. Measure actual payments, refunds, traffic source and completion rates. At a hypothetical $2.99 price and 30% fee, 48 paid copies cover $100 in fixed cost before tax and refunds. Stop adding inventory until real purchasers appear. The ZIP contains exactly one self-contained index.html and can be played offline. The game makes no network requests.

## 2. Look for capacity limits in payout rules

Some issuers give priority to small holders in oversubscribed buybacks. The cash advantage depends on the number of ordinary shares left unfilled and what those shares are worth afterward. Eligibility limits can make the strategy useless at large scale. Ownership is aggregated across accounts.

I inspected ten selected 2026 US-listed issuer offers with odd-lot language and available price data, including seven with resolved results. This is a small retrospective sample, not a universe-wide or prospective test. Excluding unresolved and unobserved events may introduce selection bias. The [SEC search](https://www.sec.gov/edgar/search/) and issuer links support review. The individual evidence records include the first ten available USD closes from Yahoo Finance's chart service, subject to the time limits below.

Model a new holder of 99 shares total, tendering all at the clearing price and meeting all priority conditions. Allow a $25 fixed fee and 0.10% entry friction. Ignore tax, FX, opportunity cost, dividends, other fees and paying-agent delays. Test against a cost limit determined by the originally stated floor. Use the first close strictly after filing as a proxy for a fill. Only enter if 99 times the offer floor exceeds 99 times the close including friction plus the fee. Measure a qualifying entry using the final issuer price. The closing price is a proxy, not proof that an order could have filled. Capital can be lost if terms change or the offer fails.

| Issuer | First close | Original floor | Final | Unfiltered net | Ordinary fill |
|---|---:|---:|---:|---:|---:|
| YEXT | $5.53 | $5.75 | $5.75 | −$3.77 | 38.5% |
| WIX | $93.89 | $80 | $92 | −$221.41 | 100% |
| SCHL | $38.86 | $36 | $40 | +$84.01 | 100% |
| EXFY | $1.14 | $0.98 | $1.20 | −$19.17 | 100% |
| ABUS | $5.20 | $5 | $5 | −$45.31 | 55.6% |
| UTMD | $74.18 | $75 | $75 | +$48.84 | 100% |
| MYPS | $4.93 | $4.30 | $5.50 | +$30.94 | 100% |

The first-session rule took zero positions. The comparison entering all seven regardless of spread lost $125.87 in aggregate. It assumes valid odd lots are filled in full where available and ordinary participation for UTMD. SEER, BARK and GTE remained unresolved in this snapshot.

[Utah Medical's definition](https://www.sec.gov/Archives/edgar/data/706698/000109690626001428/utmd_exa1a.htm) required beneficial ownership by September 21, before the September 24 filing. Its [final results](https://www.sec.gov/Archives/edgar/data/706698/000109690626001646/utmd_sctoia.htm) show only 327,740 of 650,000 shares purchased. An ordinary holder could have received the modeled $48.84, but the test excludes this case from the priority strategy.

After viewing the data I tried up to ten post-filing closes, stopping seven calendar days before the original expiration. Only [Yext](https://www.sec.gov/Archives/edgar/data/1614178/000110465926012359/tm265607d1_ex99-a1a.htm) passed. The February 12 price of $5.34 implied $528.66 invested and $15.06 modeled net at the [final price of $5.75](https://www.sec.gov/Archives/edgar/data/1614178/000110465926032449/tm265607d12_ex99-a5e.htm). The general proration factor was about 38.5%. Pricing the unfilled portion at $4.72 on March 23 estimates an incremental $62.71 from priority relative to ordinary participation. That comparison is already reflected in full acceptance. Do not add it to the $15.06.

**Next test.** Freeze the rule for new filings, log every candidate, cancellation and amendment, confirm broker participation and fees, and paper-test fills using executable quotes. A 10% adverse move on the one exploratory entry would cost about $53 before fees. The filing scanner is a research aid. It does not establish eligibility or execute orders.

## 3. Search an objective cash-prize benchmark

The [Hutter Prize](http://prize.hutter1.net/) advertised a minimum €5,000 award for at least 1% improvement on a posted 100,424,672-byte record for the compressor and self-extracting archive combined. A conservative budget is 99,420,424 bytes. The [rules](http://prize.hutter1.net/hrules.htm) also restrict resources and require verification. Check for later or pending [records](https://mattmahoney.net/dc/text.html) before attempting an entry.

The search evaluated 35 configurations on the first 1,000,000 bytes and froze the smallest one. The selected transform substituted 15 common text and markup fragments before Bzip2. The full test included that calibration prefix, split the official enwik9 file into 125 blocks, and restored every byte. The matched blockwise baseline used the same framing and header allowance.

| Quantity | Bytes |
|---|---:|
| Original | 1,000,000,000 |
| Plain Bzip2 with matched framing | 254,226,965 |
| Selected archive | 252,561,714 |
| Improvement | 1,665,251 |
| Excess above test budget | 153,141,290 |

The archive alone fails the size requirement, even before adding executables. The result rules out this pipeline. It says little about other prize categories or fundamentally different compression models.
