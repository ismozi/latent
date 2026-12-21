# First research run · December 21, 2026

US dollar observations through December 18. No orders, payments or brokerage connections. The first result is negative after modeled costs. It is useful for deciding what to test next.

| Family | Later trades | Gross USD | Base net USD | Stress net USD |
|---|---:|---:|---:|---:|
| Share classes | 83 | 193.37 | −56.68 | −242.08 |
| Index trackers | 34 | −1.34 | −106.38 | −182.92 |
| Funds hedged with ETFs | 47 | 146.79 | −67.59 | −189.37 |
| Local model | 39 | 160.30 | −17.07 | −118.00 |

The local model's later sample broke even at approximately 3.91 basis points of friction per fill with base financing and borrowing unchanged. That threshold is a sensitivity calculation. It gives no evidence that those executions could have been achieved. The seven forward observations include two forecasts on one pair. None was scored at launch.

## Search and tests

The development window ran from June 2022 through May 2024. Validation ran from June 2024 through May 2025. The later test ran from June 2025 through December 18, 2026. Trade windows crossing a split are excluded. Input normalization uses only preceding observations. The model was developed after the rule results had been examined. The archive is exploratory. Only newly recorded forward observations can serve as prospective evidence.

Each of three rule families tries five lookbacks, four thresholds, four holding periods and both reversion and divergence. Each contributes 160 rules. Only the top eight by penalized development score compete in validation. The score subtracts the best positive month and the square root of summed squared trade outcomes. A large penalty discourages fewer than twenty trades. One rule per family reaches the later test even if validation was negative. The adaptive search repeats using a rolling two years followed by a year of validation and updates after seven calendar days of new price coverage. Adaptive results have a separate label.

An additional 96-tree regressor learns from 9,853 overlapping examples using lagged returns, standardized relative prices, volatility and family indicators. It forecasts a five-session difference in returns between the two legs. The training target is clipped at ±500 basis points. Five entry thresholds were compared on validation data. Reusing data for optimization risks finding chance patterns. There is no claim of statistically significant excess return.

Each simulated position has $1,000 long exposure and $1,000 short exposure. Family tests allow up to four concurrent positions and no reuse of an occupied symbol. Individual dedicated pair tests are separate. The entry and exit use dividend-adjusted opening price approximations. Base friction is 5 basis points on each of four $1,000 fills, with 3% annual short borrow and 5% financing on gross exposure. Stress doubles friction and borrow. The valuation ignores taxes, FX, account requirements, recalls, executable depth and precise settlement. Market prices come from [Yahoo Finance](https://finance.yahoo.com/). Public rolling histories can be revised. The universe was selected in hindsight. Differences in voting rights, underlying risk, fees and asset mix can justify persistent gaps. The fund model uses an extra session of NAV delay and a liquid ETF as an imperfect hedge. An untradeable NAV is never used for a fill.

Separate discovery compares two consecutive windows of daily returns across 509 previously unspecified pairs. It requires correlation at least 0.75 in both windows and a 20-session volatility ratio below one. The six highest-ranked early nominations all lost after modeled costs on the later sample. Current nominations use newer data. Do not interpret current nominations as validated by past rankings.

## Corporate actions

The filing reader uses [SEC EDGAR](https://www.sec.gov/edgar/search/). It bounds document requests, filters by form, keywords and issuer, and caches text. It does not establish completeness or current deal status. The launch sample includes 24 documents and seven indicative merger calculations. For example, the [RXO proxy](https://www.sec.gov/Archives/edgar/data/1929561/000114036126047703/ny20083642x4_defm14a.htm) describes elections subject to proration. At matched historical closing prices the mixed consideration implied about 0.35% gross, while the cash-only election implied 2.89%. Assuming an unrestricted election would be misleading.

Start future assessment with timestamped out-of-sample signals and independently observed trading costs. Keep strategies in simulation until evidence persists under realistic adverse scenarios.
