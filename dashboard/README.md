# judgecheck dashboard

React + Redux Toolkit trace explorer for a JudgeCheck report. It loads
`src/data/sample-report.json`, a sample fixture generated from the
labelled sample traces in `../examples/sample_traces.jsonl` in the same
shape as the static HTML report: per judge, a summary (total, passes,
pass rate, Wilson 95% interval) and one result per trace (trace id,
PASS/FAIL verdict, rationale), plus trace input, output, and model.

This is sample data. It is not a real model run and not a measured eval
result. The verdicts come from deterministic sample rules in
`scripts/generate_sample_fixture.py`, not an LLM judge. Regenerate the
fixture from the repo root with:

```bash
python dashboard/scripts/generate_sample_fixture.py
```

## Run

Requires Node.js 18 or newer. Versions are pinned in `package.json` and
`package-lock.json`.

```bash
cd dashboard
npm ci
npm run dev
```

Then open the URL Vite prints. `npm run build` writes a static build to
`dashboard/dist/`.

## What it does

Redux state (`src/features/traces/tracesSlice.js`) holds the report, the
selected judge (RelevanceJudge or GroundingJudge sample results), a text
filter over trace id, input, output, and rationale, and a verdict filter
(All, PASS, or FAIL). Memoized selectors derive the filtered traces and
the results summary shown on the page.

## Usage

1. Pick a judge in the Judge select. The summary and the trace rows
   switch to that judge's sample results.
2. Type in Search traces to keep only traces whose id, input, output, or
   rationale contains the text. The hint under the box names those
   fields.
3. Pick PASS or FAIL in the Verdict select to keep only that verdict, or
   All to keep both.
4. Click Clear filters to reset the search and verdict and show every
   trace for the selected judge again.

When the filters match nothing, the table is replaced by an empty state
that says no traces match the current filters and offers a Clear
filters and show all traces button. The summary still shows the judge's
totals, with a showing line of 0 of 6 traces for the sample fixture.

## What you will see

No screenshot is committed. The only report the dashboard can load today
is the labelled sample fixture, and a screenshot of it could be quoted
out of context as if its numbers were a measured eval. In words, top to
bottom: the `judgecheck dashboard` heading, a note naming the data as
sample data, the Filters section (Judge, Search traces, Verdict, Clear
filters), a Summary section (total traces, passes, pass rate, Wilson 95%
interval, and a showing line), and a Traces table (trace id, verdict,
input, output, rationale). For the sample fixture the summary reads 6
total traces, with 4 passes and a 66.7% pass rate for RelevanceJudge and
3 passes at 50.0% for GroundingJudge. Those are sample numbers from
deterministic sample rules, not a measured result.

## Accessibility

Every filter control has a visible label tied to the control with
`htmlFor` and `id`, the search box carries a description naming the
fields it matches, and each section is a named region through its
heading. The traces table has a caption and `scope="col"` column
headers. The showing line is announced politely when filters change, and
the empty state is a status region, so a screen reader hears that
nothing matched instead of meeting a missing table. The component tests
in `src/App.test.jsx` cover the labels, the table name and headers, and
the empty state, including clearing filters from it.

## Tests

```bash
cd dashboard
npm ci
npm test
```

Tests run offline after install: reducer and selector tests in
`src/features/traces/tracesSlice.test.js` and component tests in
`src/App.test.jsx` (Vitest, Testing Library, jsdom).
CI does not run them yet: `.github/workflows/ci.yml` has only the
Python job, so run `npm test` locally before pushing dashboard changes.

## Not done yet

- Loading a real report file. The Python CLI writes a static HTML
  report, not JSON, so there is no real report JSON to load yet. The
  fixture defines the shape a future JSON report export would use.
- No backend, auth, or hosting. This is a local explorer for one report.
