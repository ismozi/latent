# Latent · Opportunity lab

A workspace for testing ways to earn money from model capabilities. Begin with a costly decision, ask what digital evidence already exists, and define an answer the buyer could verify for much less than the original work cost. Then compare the model to a simpler alternative under the same conditions.

## Start here

Open **Reuse solved support tickets → Evidence** and inspect the misses. Compare a correct suggestion, a false suggestion and a question whose answer was withheld. Open **Economics** to vary the value of a correct link and the time wasted by a bad one.

The source archive includes the compiled interface and the original five model responses. For a local install use Python 3.12. In the extracted directory on macOS or Linux, run the following commands.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
HOST=127.0.0.1 python3 server.py
```

On Windows PowerShell use these commands.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:HOST = "127.0.0.1"
.venv\Scripts\python.exe server.py
```

Visit [the local dashboard](http://127.0.0.1:3000/?lab=digital). The Cloud preview uses an authenticated gateway and listens on all interfaces. Use the loopback setting shown above for a personal installation. This app has a single shared database with no separate user accounts. Do not expose it to an untrusted network.

## Discover a new use

1. **New hypothesis → Original idea** builds a prompt from a market or constraint. Give it to a model in a separate conversation. It asks for a testable digital opportunity, buyer, deliverable, verification process, competing solution and reasons to stop.
2. Inspect the model's proposed cases, answers and baseline predictions before pasting the JSON into Latent. Generated examples and proposed costs are unverified. Replace the examples with independently labeled evidence wherever possible.
3. **Test model** gives a fresh solver only the task and the evidence. Use a new session without access to the answer key. Paste the resulting JSON array and record the model name. The same challenge can compare multiple models. The overview uses the latest submission. Evidence retains the full history.
4. **Business case** describes the person who might pay, what they would receive, what would disprove the idea and a proposed pitch. **Economics** estimates direct profit before overhead and saves field notes. The pilot prices are illustrative, with no customer commitments.
5. **Explore another market** transfers a tested method to a fresh industry, prioritizing the gap against the strongest comparison. **Built-in test** offers 20 combinations of four mechanisms and five digital industries. **Import JSON** accepts arbitrary tasks with short exact answers. A downloadable example is in the form.

## Real support benchmark

The public trial uses [Blender Stack Exchange](https://blender.stackexchange.com/) titles and community duplicate links from the [Stack Exchange API](https://api.stackexchange.com/docs/advanced-search). We sampled 32 questions from a page of 100 recently closed questions, restricting to a single linked original with an answer, distinct original IDs and short titles. The candidate index contains 24 original titles in random order. The eight other originals are absent. The intended output is the matching letter or NONE. The model saw all queries and candidates at once. Both TF-IDF methods searched each query separately. The comparison thresholds were chosen after recording the model output and before computing scores. The index is small and public data may be present in model training. Duplicate judgments are a proxy for reuse, not a guarantee that a fix works.

| Method | Correct links | Wrong links | Correct abstentions | Missed links | Total correct |
|---|---:|---:|---:|---:|---:|
| Codex in this conversation | 20 | 3 | 7 | 2 | 27/32 |
| Word TF-IDF with 0.15 cutoff | 17 | 12 | 2 | 1 | 19/32 |
| Character TF-IDF with 0.24 cutoff | 15 | 14 | 2 | 1 | 17/32 |

A support lead could buy a retrospective audit before adopting a tool. Count the time saved by a correct link net of review time, then subtract the time spent rejecting wrong suggestions. At 15 minutes saved, three minutes lost and $60 per hour, the incremental benefit over word matching would be (3 × 15 + 9 × 3) ÷ 32 = $2.25 per ticket. Under these assumptions a $500 pilot would break even at 223 similar tickets. No time, payment or demand was measured. Compare against the buyer's current system and include setup and maintenance before investing.

To replicate on private records use **New hypothesis → Ticket CSV**. The [example](public/tickets.csv) has two columns, ticket and original. Each incoming title belongs in the first column. The second holds the prior resolution title or is blank when nothing fits. Include 4–100 distinct incoming titles and 2–26 distinct resolution titles. Latent constructs an archive from the second column, shuffles its labels and computes both retrieval alternatives. Use a representative no-match share, independently chosen records, and a human reviewer. Review all suggestions before applying them.

The [attributed archive](reports/digital/archive.json) contains source links, titles, authors, license versions, the model prompt and response. Individual Stack Exchange titles belong to their contributors under the indicated [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/), [3.0](https://creativecommons.org/licenses/by-sa/3.0/) or [4.0](https://creativecommons.org/licenses/by-sa/4.0/) license. Titles were HTML-decoded and rearranged for the benchmark. Retain attribution and license information when sharing. Use [the scored trial log](reports/digital-results.csv) to audit predictions.

## Synthetic comparisons

| Experiment | Codex | Simple baseline | Additional comparison |
|---|---:|---:|---|
| Match unbilled game features | 12/12 | 2/12 | Word overlap alone is a weak baseline |
| Pick compatible service packages | 8/8 | 7/8 | Exact subset search reached 8/8 using structured terms |
| Infer missing pricing rules | 8/8 | 0/8 | Direct parameter search reached 8/8 |
| Find migration discrepancies | 8/8 | 0/8 | Comparing structured boundary values reached 8/8 |

The non-model comparisons for bundles and migration start with normalized inputs. Matching vendor prose and extracting conditions may account for much of the practical work. The pricing test assumes the shape of the tariff is known. Each inferred formula must reproduce 20 held-out quantities. A migration test accepts any input producing a real difference. Decisions on delivered extras require human confirmation of the actual contract.

These are exploratory trials from the same Codex conversation that designed the generators. The case keys were not shown before answers were recorded. Generator familiarity, small sample sizes and curated tasks limit interpretation. A lead is the difference in percentage points against the best included comparison. The app does not claim statistical significance, novelty, an advantage over every model or financial returns. All five response records are available in [reports/digital](reports/digital).

## Scheduling and connecting a model

By default the digital lab prepares one new built-in test each hour while the server is awake. It stops creating combinations once all 20 pairings are covered. Scheduling can be paused in **Discovery settings**. The private preview uses manual model exchange. It does not have access to a model API key or to the current chat.

For optional automated inference on a trusted installation, configure these process environment variables before starting the app.

| Variable | Purpose |
|---|---|
| LATENT_CHAT_URL | Full OpenAI-compatible chat completions endpoint including the path |
| LATENT_MODEL | Deployed model identifier |
| LATENT_MODEL_KEY | Optional secret for the endpoint. Keep it out of project files |
| LATENT_AUTO_MODEL | Set to 1 only to authorize scheduled model calls and possible usage charges |

A connected model can be invoked manually. With automatic calls enabled, each interval uses at most one request. It evaluates pending synthetic or generated trials, transfers mechanisms into untested markets, and then alternates original proposals and blind tests. Requests are independent. Scheduled solver calls do not include answer keys. Generated keys can still be wrong. The proposer receives the configured focus and recent non-imported titles. Imported records are excluded from scheduled model requests. Manual model calls send the visible prompt to your endpoint. Do not paste private data into a third-party model without permission. No generated code runs on the server.

## Storage, validation and optional collection

The database defaults to data/lab.db. Use LATENT_DB to change it. Imported histories, cases, model submissions and notes persist there in plain text. The ZIP omits the working database. Back up the database with the server stopped. Use one server per database. For an empty test database set LATENT_SKIP_SUITE=1 on first start. The prior [Signal lab](SIGNAL-LAB.md) is at /?lab=signals. Existing runs are kept. At migration the schedule moves to the digital lab and the physical schedule pauses.

The Python backend uses FastAPI and SQLite. For frontend development use Node 22.12+ or Node 24 with npm ci and npm run build. Run npm test for the engine and API tests. With Python Playwright and Chromium installed, run python3 tests/digital_browser.py and python3 tests/browser.py for isolated browser tests on ports 3412 and 3411.
