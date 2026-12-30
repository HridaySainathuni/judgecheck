# Decisions

Each entry records a choice, the alternatives considered, and why the choice won.

## Python package with src layout

Date: 2026-11-12

Choice: judgecheck is a standalone Python package, laid out with the source under `src/judgecheck`, built with hatchling, tested with pytest, linted with ruff.

Alternatives considered:

- Flat layout with the package at the repo root. Simpler to start, but tests can import the local package by accident instead of the installed one, which hides packaging mistakes.
- A module inside the resume-tailor-saas repo. The eval toolkit is a general tool, not part of the resume app, so it deserves its own repo and release history.
- Poetry or PDM instead of plain pip and pyproject. Both are fine tools, but they add a lockfile and a workflow the project does not need yet. Plain pip with an editable install keeps the setup light.

Why: the src layout forces tests to run against the installed package, which is how users will use it. Hatchling is the smallest build backend that supports the layout, and pytest plus ruff match the setup used in the other portfolio projects.

## One shared TraceRecord for every loader

Date: 2026-11-13

Choice: every loader returns `TraceRecord` values from `src/judgecheck/records.py`, with fields `trace_id`, `timestamp`, `messages`, `output`, `model`, `metadata`, and `source`. `timestamp` and `model` are optional and default to `None`, `metadata` defaults to an empty dict, and `source` records where the trace came from.

Alternatives considered:

- A separate record type per source, one for JSONL and one for LangSmith. That would push format handling into every judge and reliability check instead of keeping it in the loaders.
- Plain dicts with no shared type. Simpler to start, but nothing enforces which fields exist, and typos in field names would fail silently downstream.

Why: judges and reliability checks should only ever see one shape. The loaders own the messy mapping from each source format, and everything after ingestion works with the same fields.

## JSONL and LangSmith loaders

Date: 2026-11-14

Choice: two loaders in `src/judgecheck/ingest.py`, both returning a list of `TraceRecord`. `load_jsonl` reads one trace dict per line from a JSONL file, skipping blank lines. `load_langsmith` reads a LangSmith JSON dataset export, either a list of examples or an object with an `examples` key. LangSmith inputs map to messages: a `messages` list passes through, a single string input becomes one user message, and anything else is serialized as JSON in one user message. LangSmith outputs map to the record output: an `output` key wins, a single string value is used as-is, and anything else is serialized as JSON.

Alternatives considered:

- One loader with a format flag. That would mix two very different parsing rules in one function and make each harder to test on its own.
- Requiring LangSmith exports to be normalized into JSONL first. That puts work on the user for a mapping the toolkit can do itself.

Why: two small loaders are easier to test than one loader with a branch, and each loader keeps its source format knowledge in one place. JSONL is strict about required fields because a hand-built trace file should fail loudly. LangSmith is lenient about missing fields because exports vary, so missing ids become `langsmith-<index>`, missing inputs give no messages, missing outputs give an empty output, and a missing or unparseable timestamp gives `None`.

## MalformedTraceError for bad traces

Date: 2026-11-14

Choice: one error type, `MalformedTraceError`, a subclass of `ValueError`, raised whenever a trace file cannot be loaded. JSONL errors name the file and the offending line number. A file that is not valid JSON, or an example that is not a JSON object, raises too. A bad line fails the whole load instead of being skipped.

Alternatives considered:

- Skipping bad lines and warning. That would silently drop traces, so a judge score could be computed over fewer traces than the user expected with no clear sign.
- Returning a result object that carries errors alongside records. That forces every caller to check for errors, and most callers would forget.
- Raising plain `ValueError`. That gives callers no way to tell a bad trace file apart from any other value error.

Why: one named error type lets callers catch exactly this failure, and failing the whole load with the file and line number makes a bad trace easy to find and fix. Raising instead of skipping keeps the trace count honest.

## One Judge protocol with prompt and model set at construction

Date: 2026-11-18

Choice: every judge implements the `Judge` protocol in `src/judgecheck/judges.py`: one `judge` method that takes a `TraceRecord` and returns a `Judgement` with a boolean `verdict` and a string `rationale`. Each judge calls an LLM through the Anthropic SDK, with the prompt template and model set at construction and the API key read from the `ANTHROPIC_API_KEY` environment variable. A pre-built client can be injected instead, which the tests use to avoid network calls.

Alternatives considered:

- A single judge class with a mode flag for each check. That would mix the prompts and verdict parsing for different checks in one class, and adding a check would mean editing the class instead of adding a new one.
- A plain function per judge. Functions cannot hold a configured prompt, model, and client together, so every call site would repeat that setup.
- Reading the API key from a config file. An environment variable is the standard way to pass secrets to a CLI tool, and it keeps keys out of the repo.

Why: one protocol means the reliability checks in later milestones can run any judge the same way, without knowing which check it performs. Prompt and model at construction let a user tune a judge for their own traces without editing library code. The env API key keeps the secret out of the code, and injecting a client keeps the tests fast and offline.

## Relevance and grounding as the first two judges

Date: 2026-11-18

Choice: the first two judges are `RelevanceJudge` and `GroundingJudge`. `RelevanceJudge` checks whether the trace output answers the trace input. `GroundingJudge` checks whether every claim in the trace output is supported by the trace input, with no invented claims. Both follow the `Judge` protocol and share the same construction pattern: prompt template and model configurable, client injected or built from the environment.

Alternatives considered:

- Starting with a style or tone judge. Style is subjective and varies by use case, so a style verdict is hard to trust as a reliability signal.
- Starting with a judge that scores on a scale instead of a yes or no verdict. A scale adds calibration work before the toolkit can even report a pass rate, and the reliability checks need binary outcomes first.
- Building more judges before shipping these two. Each new judge is cheap to add under the protocol, so the two most common failure modes are worth shipping first and the rest can follow.

Why: relevance and grounding are the two most common ways an LLM answer goes wrong in a way a judge should catch: an answer that misses the question, and an answer that invents facts. A judge that cannot catch those two is not useful, so they come first. Both are binary verdicts, which the later reliability checks can count directly.

## Wilson score interval for judge rates

Date: 2026-11-20

Choice: `wilson_interval` in `src/judgecheck/stats.py` reports a judge rate, for example the share of traces a judge marked relevant, as a Wilson score interval at a chosen confidence level, defaulting to 95 percent. With zero trials there is no information, so the interval is the full [0, 1] range. The function is pure: it takes counts and returns a pair of floats.

Alternatives considered:

- The normal approximation, also called the Wald interval: `p_hat` plus or minus `z` times the standard error. It is the textbook default, but it breaks down exactly where judge evals live. With small samples it can produce bounds outside [0, 1], and with a rate near 0 or 1 it collapses to a zero-width interval, which claims certainty the data does not support.
- The exact Clopper-Pearson interval. It guarantees coverage, but it is wider than Wilson and needs a beta distribution, which adds a dependency or hand-rolled math for no practical gain at these sample sizes.
- Bootstrapping the interval. Resampling works, but it is slower, nondeterministic unless seeded, and harder to explain in a report than a closed-form interval.

Why: judge evals usually run on tens of traces, not thousands, and a rate of 0 or 1 is common when a judge is consistent. Wilson stays inside [0, 1], stays honest at the edges, and needs only the counts, so a report can print it next to any rate without extra machinery.

## Cohen's kappa for judge vs human agreement

Date: 2026-11-20

Choice: `cohens_kappa` in `src/judgecheck/stats.py` measures agreement between a judge's labels and human labels as Cohen's kappa. 1.0 is perfect agreement, 0.0 is agreement equal to chance, and negative values mean agreement worse than chance. The function is pure: it takes two label lists and returns a float.

Alternatives considered:

- Raw agreement, the share of labels where judge and human match. It is easy to read, but it rewards a judge that always picks the majority label. If 90 percent of traces are relevant, a judge that says relevant every time scores 90 percent agreement while telling the user nothing.
- Percent agreement with a fixed threshold, such as requiring 80 percent. A threshold does not fix the problem above, it just moves it: the same always-relevant judge passes the threshold on an unbalanced set.
- Krippendorff's alpha. It handles more raters and missing labels, but the toolkit compares one judge against one human label set, so the extra generality adds complexity the milestone does not need.

Why: kappa subtracts the agreement expected by chance from the observed agreement, so a judge only scores well when it agrees with humans beyond what guessing the majority label would give. That is the number a user needs before trusting a judge score, and it takes nothing more than two label lists to compute.

## Perturbation stability checks

Date: 2026-11-22

Choice: `run_perturbation_check` in `src/judgecheck/reliability.py` runs a judge on a trace and on deterministic surface perturbations of its output: case change, extra whitespace, and trailing punctuation change. It returns a `PerturbationReport` with the original verdict, whether the verdict stayed the same across every perturbation, and the per-perturbation verdicts. The original trace is never modified; each perturbed run gets a copy with only `output` changed.

Alternatives considered:

- Semantic paraphrases of the output. A paraphrase changes meaning, so a verdict flip would be expected rather than a sign of unreliability, and generating paraphrases needs an LLM call, which makes the check nondeterministic and slow.
- Random fuzzing of the output. Random changes are not reproducible, so two runs of the same check could disagree and a failure could not be replayed.
- Adversarial prompts designed to trick the judge. That tests a different property, whether a judge can be manipulated, rather than whether it is stable on ordinary surface variation.
- Checking stability by running the judge twice on the same trace. That only catches nondeterminism in the judge itself, not sensitivity to how the output happens to be written.

Why: a verdict should depend on what the output says, not on its casing, spacing, or trailing punctuation. Surface perturbations are deterministic, free, and fast, so the check runs offline in CI and any flip names exactly which surface detail the judge reacted to. A stable verdict is not proof the judge is right, but an unstable one is a clear sign its scores cannot be trusted.

## Cross-judge agreement with kappa

Date: 2026-11-22

Choice: `run_cross_judge_agreement` in `src/judgecheck/reliability.py` runs two judges over the same traces and returns a `CrossJudgeAgreement` with both verdict lists, the raw agreement rate (the share of traces where the verdicts match), and Cohen's kappa between the verdict lists, computed by `cohens_kappa` in `src/judgecheck/stats.py`.

Alternatives considered:

- Raw agreement alone. It is easy to read, but it rewards two judges that both pick the majority label. If 90 percent of traces are relevant, two always-relevant judges score 90 percent agreement while telling the user nothing about whether they actually agree on the hard cases.
- Kappa alone. Kappa corrects for chance, but a single number hides where the judges diverge. Keeping the verdict lists lets the caller look at the specific traces the judges disagreed on.
- Comparing each judge against human labels instead. That is the right check when human labels exist, and `cohens_kappa` already supports it, but it needs labelled data. Cross-judge agreement works with no human labels at all, so it can run on any trace set.
- Requiring the rationales to match as well as the verdicts. Two judges can reach the same verdict for different reasons, and rationale text is free-form, so matching it would be stricter than the verdicts the toolkit reports.

Why: two independent judges that agree beyond chance are more trustworthy than one judge alone, and disagreement between them flags traces where the verdict is genuinely uncertain. Kappa is the number that says whether the agreement beats chance, and the raw rate is the number a user reads first, so the check reports both and keeps the verdict lists for inspection.

## argparse CLI with an injectable judge

Date: 2026-11-24

Choice: the CLI in `src/judgecheck/cli.py` is built on `argparse`, with `main(argv=None, judge=None)` as its entry point. The two positional arguments are the JSONL trace file and the path of the HTML report to write. When no judge is passed, `main` builds a default `RelevanceJudge`; when a judge is passed, it is used as-is. The default judge reads the `ANTHROPIC_API_KEY` environment variable, like every other judge in the toolkit.

Alternatives considered:

- A click or typer based CLI. Both add a dependency and their own argument parsing model for a command that takes two positional arguments and no options. `argparse` is in the standard library and needs no extra install.
- A `console_scripts` entry point in `pyproject.toml`. That would install a `judgecheck` command, but packaging and distribution are a later milestone. Until then the module runs directly with `python -m judgecheck.cli`, which keeps the milestone free of packaging decisions.
- Hardcoding the `RelevanceJudge` inside `main` with no injection point. That would make the CLI untestable without a network call and an API key, since every test run would judge real traces through the Anthropic API.
- Passing the judge choice as a CLI flag, such as `--judge relevance`. That adds a dispatch layer and a string-to-class mapping for a choice that is one line of code for a library user, and it would still need an injection point for tests.

Why: `argparse` keeps the CLI dependency-free and the help text comes free. An injectable judge keeps the CLI testable offline: the tests pass a small judge that checks trace outputs directly, so the suite runs in CI with no API key and no network. The default `RelevanceJudge` keeps the common case a one-liner, and the judge stays a plain `Judge` protocol value, so any judge built for the library works from the command line without changes.

## Static HTML report from a pure render function

Date: 2026-11-24
Choice: `render_report` in `src/judgecheck/cli.py` is a pure function: it takes a list of `TraceResult` values plus the pass count, total, and Wilson interval bounds, and returns the full report as an HTML string. It does no I/O and makes no LLM calls. The CLI writes that string to the output path with `Path.write_text`. The report is a single self-contained HTML file with inline CSS: a summary table (total traces, passes, pass rate, and the Wilson 95 percent interval) and one row per trace with its trace id, PASS or FAIL verdict, and rationale. Trace ids and rationales are HTML-escaped before they are inserted.

Alternatives considered:

- A Jinja2 template. A template engine would separate markup from code, but it adds a dependency for a report with two tables, and a template file would need to be shipped with the package and found at runtime.
- A live web report served over HTTP. A server would let the report update as new traces arrive, but it adds a running process and a port to a tool whose job is to produce a record of one run. A file can be opened anywhere, attached to a message, or archived.
- A Markdown or JSON report instead of HTML. Markdown renders unevenly across viewers and JSON is not readable at a glance. HTML opens in any browser with tables the reader can scan, and it is still plain text a script can parse.
- Building the HTML inside `main` alongside the file write. That would mix rendering with I/O and make the markup untestable without running the whole CLI. A pure function can be tested by calling it and checking the string.

Why: a pure render function is testable in isolation, including the escaping of trace content, and it keeps the CLI thin: load traces, run the judge, render, write. Static HTML needs no server and no JavaScript, so the report works as a file on disk and stays readable years later. Escaping keeps trace content from breaking the markup or injecting HTML into the report.

## Packaging with hatchling and a console script

Date: 2026-12-05

Choice: judgecheck ships as a hatchling-built package with a `console_scripts` entry point, `judgecheck = "judgecheck.cli:main"`, so `pip install .` puts a `judgecheck` command on PATH. The project metadata in `pyproject.toml` names the MIT license and points at the README as the long description. Users install from the repo with `pip install git+https://github.com/HridaySainathuni/judgecheck.git` or from a local checkout with `pip install .`.

Alternatives considered:

- Running the CLI only as a module with `python -m judgecheck.cli`. That works, but it makes the user remember the module path and it only works from a checkout, not from an installed package.
- Publishing to PyPI so `pip install judgecheck` works. That is the natural next step once the package is stable, but it needs an account, a release workflow, and a versioning decision the project does not need yet. Installing from the repo works today with no new accounts.
- setuptools instead of hatchling. Hatchling is already the build backend chosen in Milestone 1, it needs no extra configuration for the src layout, and switching backends for this milestone would add churn with no benefit.
- A click or typer based CLI entry point. The CLI is already argparse with `main` returning an exit code, which is exactly the shape a console script needs, so no CLI rewrite is required.

Why: the console script turns the CLI from a developer command into a user command: install, then run `judgecheck`. Hatchling already builds the package, so the entry point is a few lines of config, not a new build system. The README install section documents both install routes, and the fresh-venv install check in this milestone verifies the whole path end to end.

## Offline worked example with labelled sample traces

Date: 2026-12-20

Choice: `examples/` holds six sample traces in `sample_traces.jsonl`, a runnable `run_example.py`, and a README. Every sample trace is labelled sample in its trace id (`sample-001` and so on), its model (`sample-model`), and its metadata (`"sample": true`), so sample data can never be mistaken for a real model run. The script runs fully offline with no API key: it injects a deterministic sample judge into the CLI `main`, which passes a trace when the output contains one of the `expected_terms` in that sample trace's metadata. The generated `examples/sample_report.html` is gitignored, and tests in `tests/test_examples.py` load the sample traces through the real JSONL loader and run the script as a subprocess with no `ANTHROPIC_API_KEY` in the environment.

Alternatives considered:

- Running the example with the real `RelevanceJudge`. That needs an API key and network access, so a first-time reader could not run it, and the verdicts would change between runs.
- Committing a pre-generated report HTML file. It goes stale the moment the report format changes, and a reader learns more from generating it.
- Unlabelled realistic traces. They would read like real eval data and could be quoted as results, which sample data must never be.
- Shipping the example inside the package as a module. Examples are for readers of the repo, not for installed users, so they stay out of the wheel.

Why: the injectable judge in the CLI exists exactly for this. A deterministic sample judge makes the first run free, offline, and reproducible, and its limits are documented in `examples/README.md`: it checks expected terms only, so `sample-005` passes even though its output invents a claim, which is the kind of failure the real grounding judge exists to catch. Labelling every record as sample keeps the honesty rule that sample numbers are never presented as measured results.

## Composite GitHub Action with a pass-rate threshold

Date: 2026-12-22

Choice: `action.yml` at the repo root is a composite action, so other repos run it as `uses: HridaySainathuni/judgecheck@main`. It sets up Python, installs judgecheck from the action checkout (`github.action_path`), and runs `python -m judgecheck.github_action` on the `trace-file` input. That module judges the traces with the default `RelevanceJudge`, writes the HTML report, appends a Markdown summary (pass rate, threshold, Wilson interval, per-trace verdicts) to `GITHUB_STEP_SUMMARY`, writes `passes` / `total` / `pass-rate` to `GITHUB_OUTPUT`, and exits 1 when the pass rate is below the `threshold` input. The threshold is a fraction between 0 and 1, meeting it exactly passes, and an empty trace file always fails. The report, summary, and outputs are written before the exit code is decided. Inputs reach the shell through environment variables, not string interpolation, and an empty `anthropic-api-key` input leaves a job-level `ANTHROPIC_API_KEY` untouched. `examples/github-action-workflow.yml` is a copyable example workflow; it lives in `examples/`, not `.github/workflows/`, so it does not run in this repo and need a secret here.

Alternatives considered:

- A Docker action. It would pin the environment, but it needs an image build on every run or a published image to maintain, and the package already installs with pip in seconds.
- A JavaScript action. It would mean a second implementation of the threshold and summary logic outside the Python package, where the tests could not reach it offline.
- Putting the threshold check in the workflow YAML, for example comparing an output in a later step. Every user would copy that logic, and the step summary would need a second tool to format.
- Accepting the threshold as a percent, such as `80`. A fraction matches the `pass-rate` output and the Wilson interval, and values above 1 are rejected with an error instead of silently failing every run.

Why: the threshold and summary logic stays in the Python package as pure functions (`meets_threshold`, `format_step_summary`) with an injectable judge, so the whole slice is tested offline with temporary files standing in for the runner's summary and output files. Failing below the threshold is the point of running an eval in CI, and writing the evidence before failing means a red run still shows which traces failed and by how much.

## React + Redux dashboard over a generated sample fixture

Date: 2026-12-23

Choice: `dashboard/` is a Vite + React + Redux Toolkit app. It loads `dashboard/src/data/sample-report.json`, generated by `dashboard/scripts/generate_sample_fixture.py` from the labelled sample traces in `examples/sample_traces.jsonl`, in the same shape as the static HTML report: per judge, a summary (total, passes, pass rate, Wilson 95% interval) and one result per trace (trace id, PASS/FAIL verdict, rationale), plus trace input, output, and model. Redux state holds the report, the selected judge, a text filter, and a verdict filter; memoized selectors derive the filtered traces and the results summary. Dependency versions are pinned in `package.json` and `package-lock.json`, and the Vitest suite (reducer, selector, and component tests) runs offline after `npm ci`.

Alternatives considered:

- Parsing the static HTML report in the browser. The HTML is a rendering, not data; scraping it would couple the dashboard to markup details.
- Adding a JSON report export to the Python CLI in the same slice. That is the right long-term source for real reports, but it changes the CLI surface and deserves its own milestone and tests. The fixture defines the shape that export would produce.
- Plain React state with no Redux. The slice exists to build real Redux state management: one slice, actions for judge selection and filtering, and selectors the component reads through `useSelector`.

Why: the fixture keeps the dashboard honest and reproducible. Verdicts come from deterministic sample rules documented in the generator script, every record is labelled sample, and `sample-005` passes relevance while failing grounding, which shows why judge selection matters. Nothing in the dashboard presents sample numbers as measured results, and no resume claim about Redux follows until this is merged.

## Dashboard docs describe the page in words, with labelled controls

Date: 2026-12-27

Choice: the root README and `dashboard/README.md` describe what the
dashboard shows in words and document usage step by step, with no
committed screenshot. The dashboard gains explicit accessibility labels:
`htmlFor` and `id` on every filter control, a described search hint,
sections named by their headings, a table caption with `scope="col"`
headers, a politely announced showing line, and an empty state that is a
status region with its own clear-filters button. Component tests cover
the empty state (no table, 0 of 6 showing, clearing from the empty state
restores every trace) and the labels. Adding a dashboard job to
`.github/workflows/ci.yml` was attempted in the same slice and refused
by the GitHub App integration (403 on the workflow file), so CI still
runs only the Python job and the dashboard tests run locally for now.

Alternatives considered:

- Committing a screenshot of the dashboard. The only report it can load
  is the labelled sample fixture, so a screenshot would put sample
  numbers in an image that can be quoted without the sample label. A
  text description cannot be cropped away from its context and stays
  current when the layout changes.
- Leaving dashboard tests out of CI by choice. They passed locally when
  the dashboard landed, but nothing would catch a regression in the
  empty state or labels on the next change. The workflow edit needs a
  route with workflow permission; it stays an open item, not a decision
  to skip CI.

Why: the dashboard is still a sample-fixture explorer, and its docs
should say exactly that while still telling a reader how to run and use
it. Naming the controls and regions makes the page usable with a
keyboard and screen reader, and the component tests keep those labels
and the empty state from silently regressing when run locally. Loading a real report JSON
remains the next dashboard step, after a JSON export exists.

## JSON report export in the dashboard shape, loaded by file input

Date: 2026-12-30

Choice: the CLI gains `--json PATH`, which writes the same run as a
JSON report alongside the HTML report. `build_json_report` and
`render_json_report` in `src/judgecheck/cli.py` build it as a pure
function: `schema` (`judgecheck.report`), `schema_version` (1),
`sample` (false for a real run), and a `judges` list whose entries
carry an id and label, a summary (total, passes, pass rate, Wilson
95% interval), and one result per trace (trace id, PASS/FAIL verdict,
rationale, input, output, model). That is the dashboard sample
fixture shape plus the schema fields, and the fixture generator now
builds the sample through the same function with `sample: true` and
the sample label, so the two shapes cannot drift. The dashboard loads
a real export through a Load report JSON file input: the file is read
in the browser, `validateReport` checks the schema, version, and the
fields the page reads, a bad file shows a named error and leaves the
current report on screen, and Back to sample data returns to the
labelled fixture. `TraceResult` gains input, output, and model fields
so a result carries what was judged.

Alternatives considered:

- Replacing the HTML positional output with JSON when the path ends in
  `.json`. Magic by file extension hides which report a run wrote, and
  a user who wants both would judge twice and pay for two LLM runs.
- A separate `judgecheck export` subcommand. The export is the same run
  rendered twice, not a new operation, and a subcommand would break the
  two-positional-argument CLI the GitHub Action and examples rely on.
- Fetching a report from a documented path such as `/report.json` in
  the dashboard. That needs the file copied into the dashboard build
  or a server to serve it; a file input works with the static build
  and the report never leaves the browser.
- Accepting any JSON with a `judges` list and no schema check. A wrong
  file would render as empty or broken state instead of a named error,
  and a future breaking shape change would fail silently.

Why: one run should produce both the human HTML report and the machine
JSON report, from one pure builder the sample fixture also uses, so
sample and real data stay in exactly one shape and only the sample
flag and label differ. The schema and version fields let the dashboard
reject files it cannot read with a reason, and the file input keeps
the dashboard a static local page with no backend. Honest limits: the
CLI still runs one judge per run, so a real export has one judge
entry even though the shape accepts several, and the dashboard CI job
is still not wired up, so dashboard tests run locally.
