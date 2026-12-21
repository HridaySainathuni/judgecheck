# Worked example

Sample data only. Every trace in `sample_traces.jsonl` is labelled
sample: trace ids start with `sample-`, the model is `sample-model`,
and each record's metadata carries `"sample": true`. None of these are
real model runs.

Run the example offline, with no API key and no network:

```bash
python examples/run_example.py
```

That judges the six sample traces and writes
`examples/sample_report.html`, a static report you can open in any
browser. Use `--traces` and `--output` to point it at other paths.

The script uses a deterministic sample judge, not an LLM judge. It
passes a trace when the output contains at least one of the
`expected_terms` in that sample trace's metadata, and an empty output
always fails. Four of the six sample traces pass, so the report shows
a 66.7% pass rate with its Wilson 95% interval.

That judge is a stand-in so the example runs anywhere. It only checks
for expected terms, so it cannot catch an answer that adds invented
claims around the right term. `sample-005` shows this: it passes on
the expected opening hours even though its output invents a chess
club the source never mentions. To judge real traces, use the
built-in `RelevanceJudge` or `GroundingJudge` instead. They follow
the same `Judge` protocol and need `ANTHROPIC_API_KEY` set.
