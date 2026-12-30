# judgecheck

LLM eval reliability toolkit. It catches misleading judge scores with perturbation tests, agreement checks, and confidence intervals.

An LLM judge can score a de-identified response as a bad answer and sound confident while it is wrong. judgecheck exists to catch that. It takes the traces your judges already produce, runs reliability checks on them, and reports where the scores hold up and where they do not.

## Status

Milestone 6 is done: the package installs with pip and the CLI runs as the installed `judgecheck` command.

## Install

Install from the repo:

```bash
pip install git+https://github.com/HridaySainathuni/judgecheck.git
```

Or clone it and install from a local checkout:

```bash
git clone https://github.com/HridaySainathuni/judgecheck.git
cd judgecheck
pip install .
```

Requires Python 3.12 or newer.

After install, the `judgecheck` command is on your PATH. Check it with:

```bash
judgecheck --help
```

Judge a JSONL trace file and write an HTML report with:

```bash
export ANTHROPIC_API_KEY=...
judgecheck traces.jsonl report.html
```

## Worked example

See [examples/](examples/README.md) for a worked example that runs
offline with no API key: six sample traces, labelled sample, and a
script that judges them and writes an HTML report.

```bash
python examples/run_example.py
```

## Quick example

Each line of a JSONL trace file is one JSON object with `trace_id`, `messages`, and `output`:

```json
{"trace_id": "t1", "messages": [{"role": "user", "content": "What is 2+2?"}], "output": "4", "model": "gpt-4o"}
```

Load the traces and work with them as `TraceRecord` values:

```python
from judgecheck.ingest import load_jsonl, load_langsmith

records = load_jsonl("traces.jsonl")
for record in records:
    print(record.trace_id, record.model, record.output)

langsmith_records = load_langsmith("langsmith-export.json")
print(f"loaded {len(langsmith_records)} traces from LangSmith")
```

A line that is not valid JSON or lacks a required field raises `MalformedTraceError` naming the file and line number.

## Judges

A judge scores one trace and returns a verdict plus a rationale. Every judge follows the `Judge` protocol: a `judge` method that takes a `TraceRecord` and returns a `Judgement` with a boolean `verdict` and a string `rationale`.

Two judges are built in:

- `RelevanceJudge`: does the trace output answer the trace input?
- `GroundingJudge`: is every claim in the trace output supported by the trace input, with no invented claims?

Both call an LLM through the Anthropic SDK, with the API key read from the `ANTHROPIC_API_KEY` environment variable. The prompt template and model are set at construction, so a judge can be tuned without editing library code.

```python
from judgecheck.ingest import load_jsonl
from judgecheck.judges import GroundingJudge, RelevanceJudge

records = load_jsonl("traces.jsonl")
relevance = RelevanceJudge()
grounding = GroundingJudge()

for record in records:
    relevance_result = relevance.judge(record)
    grounding_result = grounding.judge(record)
    print(record.trace_id, relevance_result.verdict, grounding_result.verdict)
    print(grounding_result.rationale)
```

An empty trace output returns a negative verdict without calling the LLM.

## Statistics

Two pure functions in `judgecheck.stats` quantify how much a judge score can be trusted. Neither makes LLM calls or reads files.

- `wilson_interval(successes, trials, confidence=0.95)`: returns the (lower, upper) bounds of the Wilson score interval for a rate, as a pair of floats. Use it for any judge rate, for example the share of traces a judge marked relevant. With zero trials the interval is (0.0, 1.0).
- `cohens_kappa(labels_a, labels_b)`: returns Cohen's kappa for two lists of labels, as a float. 1.0 is perfect agreement, 0.0 is agreement equal to chance, and negative values mean agreement worse than chance. Use it to compare a judge's labels against human labels.

```python
from judgecheck.stats import cohens_kappa, wilson_interval

lower, upper = wilson_interval(38, 40)
print(f"relevant: 95% Wilson interval [{lower:.2f}, {upper:.2f}]")

judge_labels = ["relevant", "relevant", "not relevant"]
human_labels = ["relevant", "not relevant", "not relevant"]
print(f"kappa: {cohens_kappa(judge_labels, human_labels):.2f}")
```

## Reliability

Two checks in `judgecheck.reliability` test whether judge scores can be trusted. Neither needs human labels.

- `run_perturbation_check(judge, trace, perturbations=None)`: runs the judge on the trace and on deterministic surface perturbations of its output (case change, extra whitespace, trailing punctuation change). Returns a `PerturbationReport` with the original verdict, whether the verdict stayed the same across every perturbation (`stable`), and the per-perturbation verdicts with a `flipped_perturbations` list naming the ones that changed the verdict. A flip means the judge is reacting to surface detail instead of content.
- `run_cross_judge_agreement(judge_a, judge_b, traces)`: runs both judges over the same traces. Returns a `CrossJudgeAgreement` with both verdict lists, the raw agreement rate (the share of traces where the verdicts match), and Cohen's kappa between the verdict lists. Kappa is 1.0 for perfect agreement and 0.0 for agreement at chance level.

```python
from judgecheck.ingest import load_jsonl
from judgecheck.judges import GroundingJudge, RelevanceJudge
from judgecheck.reliability import run_cross_judge_agreement, run_perturbation_check

records = load_jsonl("traces.jsonl")

report = run_perturbation_check(RelevanceJudge(), records[0])
print(f"stable: {report.stable}, flipped: {report.flipped_perturbations}")

agreement = run_cross_judge_agreement(RelevanceJudge(), GroundingJudge(), records)
print(f"agreement: {agreement.agreement:.2f}, kappa: {agreement.kappa:.2f}")
```

## CLI and report

Judge a JSONL trace file from the command line and get a static HTML report:

```bash
export ANTHROPIC_API_KEY=...
judgecheck traces.jsonl report.html
```

The CLI takes two positional arguments: the JSONL trace file and the path of the HTML report to write. It runs the `RelevanceJudge` over every trace, counts the passes, computes the pass rate with a Wilson 95 percent interval, and writes the report. It exits 0 on success.

The report is a single self-contained HTML file with inline CSS, so it opens in any browser with no server. It contains:

- A summary table: total traces, passes, pass rate, and the Wilson 95 percent interval for the pass rate.
- One row per trace: trace id, PASS or FAIL verdict, and the judge's rationale.

Example output for a two-trace file where one trace passes:

```
Total traces: 2
Passes: 1
Pass rate: 50.0%
Wilson 95% interval: 0.095 – 0.905
```

Add `--json PATH` to also write the same run as a JSON report:

```bash
judgecheck traces.jsonl report.html --json report.json
```

The JSON report is the dashboard shape: `schema` (`judgecheck.report`)
and `schema_version` (1) fields, `sample: false` for a real run, and a
`judges` list with one entry per judge that ran. Each judge entry has
an `id` and `label`, a `summary` (total, passes, pass rate, Wilson 95%
interval), and one result per trace (trace id, PASS or FAIL verdict,
rationale, input, output, model). Load `report.json` in the dashboard
below to explore it. `build_json_report` and `render_json_report` in
`judgecheck.cli` build the same shape for library use.

For library use, `main` in `judgecheck.cli` accepts a judge to run instead of the default `RelevanceJudge`, and `render_report` is a pure function that takes the per-trace results and the summary numbers and returns the report as an HTML string. See DECISIONS.md for why the CLI is built this way.

## GitHub Action

Run judgecheck in CI with the composite action at the root of this repo. It judges a JSONL trace file, posts the pass rate and per-trace verdicts to the job step summary, writes the HTML report, and fails the step when the pass rate is below the threshold:

```yaml
- uses: actions/checkout@v4
- name: Judge traces
  uses: HridaySainathuni/judgecheck@main
  with:
    trace-file: traces.jsonl
    threshold: "0.8"
    anthropic-api-key: ${{ secrets.ANTHROPIC_API_KEY }}
```

Inputs:

- `trace-file` (required): path to the JSONL trace file to judge.
- `threshold` (default `"0.8"`): minimum pass rate as a fraction between 0 and 1. Meeting it exactly passes. An empty trace file always fails, since zero traces is no evidence.
- `report-path` (default `judgecheck-report.html`): where the HTML report is written. The report is written even when the step fails, so upload it with `if: always()` to keep it.
- `python-version` (default `"3.12"`): Python version to run with.
- `anthropic-api-key`: pass a secret as above, or leave it out when `ANTHROPIC_API_KEY` is already set in the job environment.

Outputs: `passes`, `total`, and `pass-rate`, for later steps to read.

A full example workflow, including uploading the report as an artifact, is in [examples/github-action-workflow.yml](examples/github-action-workflow.yml). Copy it to `.github/workflows/` in the repo that holds your traces.

## Dashboard

A React + Redux Toolkit trace explorer lives in [dashboard/](dashboard/README.md). It starts on a sample report fixture generated from the sample traces, and its Load report JSON file input loads a real report exported with the CLI `--json` flag, with judge selection and text and verdict filtering over Redux state. The fixture is sample data, not a measured eval result, and it stays labelled sample until a real report replaces it. Run it with:

```bash
cd dashboard
npm ci
npm run dev
```

Then open the URL Vite prints. No screenshot is committed: the report
the dashboard shows by default is the labelled sample fixture, so a
screenshot would show sample numbers that could be quoted out of context
as if they were a measured eval. What the page shows instead, top to
bottom:

- The heading `judgecheck dashboard` and a note naming the data as
  sample data generated from `examples/sample_traces.jsonl`, not a real
  model run.
- A Load a report section: a Load report JSON file input. Pick a
  `report.json` exported by the CLI and the page switches to that
  report, resets the filters, and drops the sample label. A file with
  the wrong schema or schema version shows an error and leaves the
  current report on screen. Back to sample data returns to the
  labelled fixture.
- A Filters section: a Judge select, a Search traces box matching
  trace id, input, output, and rationale, a Verdict select (All, PASS,
  or FAIL), and a Clear filters button.
- A Summary section for the selected judge: total traces, passes, pass
  rate, the Wilson 95% interval, and how many traces the current filters
  show. For the sample fixture that reads 6 total traces and, for
  RelevanceJudge, 4 passes at a 66.7% pass rate. Those are sample
  numbers from deterministic sample rules, not a measured result.
- A Traces table with one row per matching trace: trace id, PASS or
  FAIL verdict, input, output, and rationale. When no trace matches, the
  table is replaced by an empty state saying so, with a button that
  clears the filters and shows every trace again.

Usage: load a report JSON or stay on the sample, pick a judge to
switch the summary and rows, type in the search box or pick a verdict
to narrow the rows, and clear the filters to get every trace back.
Every control has a label, the sections are named regions, and the
table has a caption and column headers, so the page works with a
keyboard and a screen reader. See [dashboard/README.md](dashboard/README.md)
for the report shape and how to regenerate the sample fixture.

## What it will do

- Ingest traces from OpenTelemetry and JSONL files and from LangSmith exports.
- Run configurable LLM-as-judge rubrics against those traces.
- Report Wilson confidence intervals on judge scores.
- Measure Cohen's kappa against human labels.

## Contributing

See DECISIONS.md for the design choices behind this project. Pull requests need tests and a passing CI run.
