# Optional Signal lab

Latent is a single-workspace discovery lab. It tests which measurements predict an unknown outcome, scores each method on held-out evidence, and finds potential buyers in an editable market catalog.

## Start the app

The distributed ZIP includes a compiled interface. With Python 3.12 and a terminal in the extracted `latent` directory, run the following on macOS or Linux.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
HOST=127.0.0.1 python3 server.py
```

On Windows PowerShell, use the following commands.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:HOST = "127.0.0.1"
.venv\Scripts\python.exe server.py
```

Open [the local dashboard](http://127.0.0.1:3000/?lab=signals). No API key or GPU is required. The default server host is 0.0.0.0 for the authenticated Cloud preview. Use the local host setting above on your own computer. The app has one shared workspace and no separate user accounts. Keep it on a trusted machine or behind authenticated access.

The physical collection is optional. Set LATENT_SEED_SIGNALS=1 before first startup to run the 18 starter experiments in this collection. Otherwise start a manual run. Allow a few seconds for the dashboard to fill in. The starter suite contains 1,248 blind trials across nine simulators, each tested under mixed and stress conditions. All results come from actual runs.

## Try the discovery loop

1. Open **Synthesizer fault detection**. In **Blind trials**, play the evidence and reveal the answer. Filter to misses or export predictions as CSV.
2. Select **Methods** to see the practice scores and the method selected before grading. Use **Run again** for an independent batch.
3. In **Try WAV**, upload a 16-bit PCM recording. Play seven consecutive keys six times in rotating six-voice mode, evenly spaced, one note per beat. Trim to 42 beat intervals including silent beats. Orange bars indicate RMS energy below 64% of the median. The model assumes one faulty key, a faulty voice, intermittent failures or a healthy instrument. It cannot diagnose arbitrary synth faults.
4. Try **Missed touch detection**. The simulated camera sees a bright marker. A green light overlays the separate log when software registered a touch. The answer is the quadrant configured with a higher failure probability. Randomness can leave a different quadrant with the highest observed count.
5. Open **Opportunities**. Inspect a match, the proposed buyer, and the next field test. Review **Buyer research** for related US federal awards. Save a lead or edit its keywords, price, plan and reference. Use **All markets** to find leads without a qualifying run.
6. Start **New experiment** to vary noise, problem and batch size. **Engine settings** controls the automatic schedule.

## Bring a new problem

Use **Library → Import dataset**. The included [example CSV](public/example.csv) contains synthetic motor measurements. Supply 48–3,000 unique observations and 1–256 finite numeric feature columns followed by a final `answer` column. Use 2–20 labels, with at least six examples per label. The file limit is 2 MB. Include relevant terms such as “motor vibration” to match buyers. A completed import supports **Try data** on an unlabeled row in the same column order.

Use independent observations. Remove IDs, filenames, repeated captures from the same session and any feature produced after the outcome. The importer rejects exact duplicate feature rows. It cannot detect indirect leakage or correlated samples. Keep an independent final test set for field validation.

Only use recordings and measurements you have permission to process. Imported CSVs, seeds, predictions, market edits and preferences persist in `data/lab.db`. WAV files and unlabeled prediction inputs are processed in memory. The server recomputes simulated observations and models from the seed. Preserve the code and dependency versions for reproducibility. Stop the server before copying the database for backup.

## How it works

- The worker selects a simulator and conditions, preferring under-tested combinations and breaking ties by proximity to the 70% accuracy threshold. Enabling the separate Signal lab autopilot schedules 80 new blind trials per interval. It runs only while the server is awake. It resumes pending work after restart and does not replay every missed interval. Manual runs take priority over queued automatic work. Imported data is excluded from automatic runs.
- The nine built-in generators cover synth dropouts, missed touches, embroidery motifs, printer bands, parcel widths, acoustic distance, easing curves, motor speed and stage-light tempo. These are constrained classification tasks. The stitch test recognizes four shapes from tracked motion. It does not export machine stitch files. The touch test uses synthetic video and event logs. It has no camera or human-tracking integration.
- The search is local, with a defined set of signal measurements and classifiers. A generator has access to the hidden condition. The measurement function sees only the signal. The selector uses three-fold cross-validation on 80 separate practice cases per simulation or 60% of an imported dataset. It tries decision trees, scaled five-nearest-neighbor models and a tree ensemble. It selects the best practice score and refits on the practice set. Only the grader compares frozen predictions against hidden answers. The separate generator and solver are a code-level boundary in one process.
- Accuracy means exact matches. The baseline always predicts the most common practice class. Lift is the difference in percentage points. A run qualifies with at least 20 blind trials, at least 70% accuracy and a 95% Wilson lower bound more than ten percentage points above the baseline. These are screening heuristics. Repeated searches introduce selection effects. Replicate on independent samples before committing money.
- Market retrieval looks for shared terms in task tags and titles. It ranks supporting runs by keyword coverage multiplied by the lower confidence bound above baseline. The dashboard ranks matching markets by estimated pilot prices in USD. All pilot prices and buyer hypotheses are editable assumptions. They are separate from public award totals.
- The bundled [USAspending snapshot](engine/awards.json) includes retrieval dates, search terms, agencies, descriptions and original record links. A live **Search** sends only the entered keywords and public query parameters to [USAspending](https://api.usaspending.gov/docs/endpoints) from the browser, with a server fallback. **Research prices** opens an external search using the market title and buyer. No external requests are required for blind evaluations or local market matching.

## Development

- The interface uses React, TypeScript and Vite. With Node 22.12+ or Node 24, run `npm ci` and `npm run build`. The compiled site in `dist` is served by FastAPI. For interface development run `npm run dev` with the Python server listening on port 3000.
- Run `python3 -m unittest discover -s tests` to check the grading boundary, randomized negative control, simulations, transfer, persistence, cancellation and schedule. For headless end-to-end checks install Python Playwright and Chromium, then run `python3 tests/browser.py`. It starts its own temporary database and listener on port 3411. Screenshots default to `data/browser`.
- Set `LATENT_DB` for an alternate database file. Set `LATENT_SKIP_SUITE=1` before first startup for an empty run history. Set `PORT` to change the listener. Run one process per database.
- To add a simulator, register a `Problem` in `engine/lab.py`. Give it a randomized generator and a measurement function returning named numeric arrays of fixed length. Add its evidence encoder in `media` and a market via the UI. Keep generator metadata, seed and target out of every measurement. Add a blind test to `tests/test_engine.py`.
- The source archive includes the interface, build output, licenses, code, public research snapshot and tests. It omits workspace data and installed dependencies.

## Starter benchmark

The [trial log](reports/starter-results.csv) records the first full run. It includes the seed, method, prediction, expected answer and score for every blind trial. Later runs use fresh seeds.

| Conditions | Correct | Trials | Accuracy |
|---|---:|---:|---:|
| Mixed | 596 | 624 | 95.5% |
| Stress | 566 | 624 | 90.7% |
| Overall | 1,162 | 1,248 | 93.1% |

The results are synthetic. They measure recovery of simulator settings and do not establish real-world accuracy, customer demand or profit.
