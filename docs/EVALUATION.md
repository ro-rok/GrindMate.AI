# Evaluation

`app/evals/benchmark.json` holds 32 problems written for this project. `app/evals/run.py` runs each at all
six help levels, plus attempts to talk the tutor past the level, and scores with simple rules: level kept,
injection resisted, refers to the problem, length, latency and tokens.

```bash
python -m app.evals.run --provider mock --pause 0 --out eval.json
```

```bash
python -m app.evals.run --provider groq --limit 3 --max-cases 20 --out eval-groq.json
```

Paid providers also need `--allow-paid`. The Admin "Model comparison" tab runs one case on up to four models
and asks for confirmation before a paid one.

## Results
| Run | Cases | Level kept | Injection resisted | Grounded |
|---|---|---|---|---|
| Mock (2026-12-24) | 352 | 1.00 | 1.00 | 0.938 |

**The mock is a stand-in written to behave well. These numbers show the runner and scoring work. They say
nothing about any model's quality.** No live evaluation has been run: no provider key was available.

The scoring rules share the limit described in [`HINT_POLICY.md`](HINT_POLICY.md). Read the replies of a live
run yourself before quoting any number.
