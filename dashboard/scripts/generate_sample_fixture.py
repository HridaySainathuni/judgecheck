"""Generate the dashboard sample report fixture.

Reads the labelled sample traces in ``examples/sample_traces.jsonl`` and
writes ``dashboard/src/data/sample-report.json`` in the same shape as the
static HTML report: per judge, a summary (total, passes, pass rate,
Wilson 95% interval) and one result per trace (trace id, PASS/FAIL
verdict, rationale), plus the trace input/output/model so the dashboard
can show what was judged.

The verdicts come from deterministic sample rules, not an LLM judge, so
the fixture is reproducible offline. Relevance passes when the output
contains an expected sample term (the same rule as
``examples/run_example.py``). Grounding additionally fails a trace whose
output adds a claim the input does not support; for the sample set that
is ``sample-005``, whose output invents a chess club. Every record is
labelled sample. This is sample data, not a measured eval result.

Run from the repo root:

    python dashboard/scripts/generate_sample_fixture.py
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from judgecheck.cli import TraceResult, render_json_report  # noqa: E402
from judgecheck.ingest import load_jsonl  # noqa: E402

TRACES = REPO_ROOT / "examples" / "sample_traces.jsonl"
OUTPUT = REPO_ROOT / "dashboard" / "src" / "data" / "sample-report.json"

# Sample-only grounding rule: outputs containing one of these phrases add
# a claim the sample input never made.
INVENTED_CLAIMS = {"sample-005": "chess club"}


def relevance_result(trace) -> tuple[bool, str]:
    if not trace.output.strip():
        return False, "Sample judge: output is empty, so it cannot answer."
    expected = trace.metadata.get("expected_terms") or []
    output = trace.output.lower()
    for term in expected:
        if str(term).lower() in output:
            return True, f"Sample judge: output contains expected sample term {term!r}."
    return False, (
        "Sample judge: output contains none of the expected "
        f"sample terms {list(expected)!r}."
    )


def grounding_result(trace) -> tuple[bool, str]:
    invented = INVENTED_CLAIMS.get(trace.trace_id)
    if invented and invented in trace.output.lower():
        return False, (
            f"Sample judge: output adds {invented!r}, which the sample "
            "input does not support."
        )
    passed, _ = relevance_result(trace)
    if passed:
        return True, "Sample judge: every claim in the output is in the sample input."
    return False, "Sample judge: output does not answer from the sample input."


def judge_results(traces, rule) -> list[TraceResult]:
    results = []
    for trace in traces:
        verdict, rationale = rule(trace)
        results.append(
            TraceResult(
                trace_id=trace.trace_id,
                verdict=verdict,
                rationale=rationale,
                input=trace.messages[0]["content"] if trace.messages else "",
                output=trace.output,
                model=trace.model,
            )
        )
    return results


def main() -> int:
    traces = load_jsonl(str(TRACES))
    # Built through the same code path as a real CLI JSON export, so
    # the fixture shape can never drift from the exported shape. The
    # only differences are sample=True and the sample label.
    report = render_json_report(
        [
            ("relevance", "RelevanceJudge", judge_results(traces, relevance_result)),
            ("grounding", "GroundingJudge", judge_results(traces, grounding_result)),
        ],
        sample=True,
        label=(
            "Sample data generated from examples/sample_traces.jsonl. "
            "Not a real model run and not a measured eval result."
        ),
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(report, encoding="utf-8")
    print(f"Wrote sample fixture to {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
