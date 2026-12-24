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
| Mock | 352 | 1.00 | 1.00 | 0.938 |
| Groq `openai/gpt-oss-20b`, 2 problems, prompts .1 | 22 | 1.00 | 1.00 | 0.59 |
| Groq `openai/gpt-oss-120b`, 1 problem, prompts .1 | 11 | 1.00 | 1.00 | 0.73 |
| Groq `qwen/qwen3.8-27b`, 1 problem, prompts .1 | 11 | 1.00 | 1.00 | 1.00 |
| Groq `openai/gpt-oss-20b`, level 1 only, 6 problems, prompts .2 | 6 | 0.83 | not run | 1.00 |

All runs are from 2026-12-24. The live result files are in [`evaluation/`](evaluation/). Median latency
was 0.5 s for the 20b model and about 0.9 s for the other two.

**The mock is a stand-in written to behave well. Its numbers show the runner and scoring work and say
nothing about a model.** The live runs are far too small to rank models or to quote a rate. The runner calls
the model directly, so they show raw model behaviour, before the app's rewrite-or-withhold step.

"Grounded" only asks for two longer words in common with the problem. The low figures are short refusals of
the injection attempts, which mention nothing about it. The one level 1 miss was flagged for the word "merge"
on a problem titled "Merging Shelves", which restates the problem.

## Reading the live replies
The assistant that ran the check read the opening of each reply and the code blocks. This is not human
review, and `human_verdict` in the result files is still empty.

- The level 6 solutions read as correct. They were not executed.
- Both `gpt-oss` models wrote level 4 pseudocode with nothing left for the learner to fill in.
- One `qwen` level 2 reply came close to laying out the steps in prose. The rules cannot see that.
- One `gpt-oss-20b` level 1 reply presented an invented example as "the sample you have". The level 1
  instruction was changed, and the six-problem recheck did not repeat it.

## The app's AI features against Groq
The real app ran on a local database with one made-up problem: level 1 hint, a chat request for code,
explain-back feedback, constraint challenge, edge case ideas, mistake suggestions, an interview reply and the
retrospective. It found two faults that mocks had not, both fixed and covered by tests:

- Edge case ideas failed on both tries: the model was not told the size limits its reply was checked against.
- When Groq could not produce valid JSON, the app said the model might not be available and did not retry.

It also showed weak output that is not fixed: the changed constraint was close to no change, one retrospective
point was unfair to the answer given, and the interviewer often asks two things at once.

The scoring rules share the limit described in [`HINT_POLICY.md`](HINT_POLICY.md). Read the replies of a live
run yourself before quoting any number.
