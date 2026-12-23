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

## Tests

```bash
cd dashboard
npm ci
npm test
```

Tests run offline after install: reducer and selector tests in
`src/features/traces/tracesSlice.test.js` and component tests in
`src/App.test.jsx` (Vitest, Testing Library, jsdom).

## Not done yet

- Loading a real report file. The Python CLI writes a static HTML
  report, not JSON, so there is no real report JSON to load yet. The
  fixture defines the shape a future JSON report export would use.
- No backend, auth, or hosting. This is a local explorer for one report.
