"""Command line tool for judgecheck.

Loads traces from a JSONL file, runs a judge over them, computes the
pass rate with a Wilson interval, and writes a static HTML report.
With ``--json PATH`` it also writes the same run as a JSON report in
the dashboard shape (see :func:`build_json_report`). The judge is
injectable: pass ``judge`` to :func:`main` (used by tests) or leave
it out to build the default
:class:`~judgecheck.judges.RelevanceJudge`, which reads the
``ANTHROPIC_API_KEY`` environment variable.
"""

from __future__ import annotations

import argparse
import html
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from judgecheck.ingest import load_jsonl
from judgecheck.judges import Judge, RelevanceJudge
from judgecheck.records import TraceRecord
from judgecheck.stats import wilson_interval

PASS_LABEL = "PASS"
FAIL_LABEL = "FAIL"

# JSON report identity. Bump the version only on a breaking shape
# change; the dashboard rejects versions it does not know.
REPORT_SCHEMA = "judgecheck.report"
REPORT_SCHEMA_VERSION = 1


@dataclass
class TraceResult:
    """One trace plus the judge's verdict and rationale for it.

    ``input``, ``output``, and ``model`` carry what was judged so the
    JSON report (and the dashboard reading it) can show it. They
    default empty for callers that only have a verdict.
    """

    trace_id: str
    verdict: bool
    rationale: str
    input: str = ""
    output: str = ""
    model: str | None = None


def _trace_input(trace: TraceRecord) -> str:
    """Return the text the trace was asked to answer.

    Same rule the judges use: the last user message when the trace
    has one, otherwise every message's content joined.
    """
    user_messages = [
        message.get("content", "")
        for message in trace.messages
        if message.get("role") == "user"
    ]
    if user_messages:
        return str(user_messages[-1])
    return "\n".join(str(message.get("content", "")) for message in trace.messages)


def judge_id_for(judge: Judge) -> str:
    """Return a stable slug for a judge, e.g. ``relevance``.

    Derived from the class name: ``RelevanceJudge`` becomes
    ``relevance`` and ``SampleKeywordJudge`` becomes
    ``sample-keyword``.
    """
    name = type(judge).__name__.lstrip("_")
    slug = re.sub(r"(?<!^)(?=[A-Z])", "-", name).lower()
    if slug.endswith("-judge"):
        slug = slug[: -len("-judge")]
    return slug or "judge"


def _judge_section(
    judge_id: str, label: str, results: Sequence[TraceResult]
) -> dict:
    passes = sum(1 for result in results if result.verdict)
    total = len(results)
    lower, upper = wilson_interval(passes, total)
    return {
        "id": judge_id,
        "label": label,
        "summary": {
            "total": total,
            "passes": passes,
            "pass_rate": round(passes / total, 4) if total else None,
            "wilson_95": [round(lower, 3), round(upper, 3)],
        },
        "results": [
            {
                "trace_id": result.trace_id,
                "verdict": PASS_LABEL if result.verdict else FAIL_LABEL,
                "rationale": result.rationale,
                "input": result.input,
                "output": result.output,
                "model": result.model,
            }
            for result in results
        ],
    }


def build_json_report(
    judges: Sequence[tuple[str, str, Sequence[TraceResult]]],
    *,
    sample: bool = False,
    label: str | None = None,
) -> dict:
    """Build a JSON report dict in the dashboard shape.

    ``judges`` is one ``(judge_id, label, results)`` triple per judge
    that ran. The shape matches the dashboard sample fixture
    (``dashboard/src/data/sample-report.json``) plus ``schema`` and
    ``schema_version`` fields naming the format. ``sample`` stays
    ``False`` for a real run; only labelled sample data sets it, with
    a ``label`` saying so. Pure function: no I/O, no LLM calls.
    """
    report: dict = {
        "schema": REPORT_SCHEMA,
        "schema_version": REPORT_SCHEMA_VERSION,
        "sample": sample,
    }
    if label is not None:
        report["label"] = label
    report["judges"] = [
        _judge_section(judge_id, judge_label, results)
        for judge_id, judge_label, results in judges
    ]
    return report


def render_json_report(
    judges: Sequence[tuple[str, str, Sequence[TraceResult]]],
    *,
    sample: bool = False,
    label: str | None = None,
) -> str:
    """Return :func:`build_json_report` as a JSON string."""
    report = build_json_report(judges, sample=sample, label=label)
    return json.dumps(report, indent=2) + "\n"


def render_report(
    results: Sequence[TraceResult],
    *,
    passes: int,
    total: int,
    lower: float,
    upper: float,
) -> str:
    """Return a static HTML report for the per-trace results.

    The report has a summary table (total traces, passes, pass rate,
    and the Wilson interval) and one row per trace with its trace id,
    verdict, and rationale. Pure function: no I/O, no LLM calls.
    """
    if total:
        pass_rate = f"{100 * passes / total:.1f}%"
    else:
        pass_rate = "n/a"
    rows = "\n".join(
        "      <tr>"
        f"<td>{html.escape(result.trace_id)}</td>"
        f"<td>{PASS_LABEL if result.verdict else FAIL_LABEL}</td>"
        f"<td>{html.escape(result.rationale)}</td>"
        "</tr>"
        for result in results
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>judgecheck report</title>
<style>
body {{ font-family: sans-serif; margin: 2rem; }}
table {{ border-collapse: collapse; }}
th, td {{ border: 1px solid #999; padding: 0.4rem 0.8rem; text-align: left; }}
</style>
</head>
<body>
<h1>judgecheck report</h1>
<h2>Summary</h2>
<table>
<tr><th>Total traces</th><td>{total}</td></tr>
<tr><th>Passes</th><td>{passes}</td></tr>
<tr><th>Pass rate</th><td>{pass_rate}</td></tr>
<tr><th>Wilson 95% interval</th><td>{lower:.3f} &ndash; {upper:.3f}</td></tr>
</table>
<h2>Traces</h2>
<table>
<tr><th>Trace id</th><th>Verdict</th><th>Rationale</th></tr>
{rows}
</table>
</body>
</html>
"""


def run(traces: Sequence[TraceRecord], judge: Judge) -> list[TraceResult]:
    """Run ``judge`` over each trace and collect the results."""
    results: list[TraceResult] = []
    for trace in traces:
        judgement = judge.judge(trace)
        results.append(
            TraceResult(
                trace_id=trace.trace_id,
                verdict=judgement.verdict,
                rationale=judgement.rationale,
                input=_trace_input(trace),
                output=trace.output,
                model=trace.model,
            )
        )
    return results


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="judgecheck",
        description=(
            "Judge traces from a JSONL file and write a static HTML report."
        ),
    )
    parser.add_argument(
        "trace_file",
        help="JSONL file of traces, one trace dict per line",
    )
    parser.add_argument(
        "output",
        help="Path of the HTML report to write",
    )
    parser.add_argument(
        "--json",
        dest="json_output",
        metavar="PATH",
        default=None,
        help=(
            "Also write the run as a JSON report at PATH, in the "
            "dashboard shape (schema judgecheck.report)"
        ),
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None, judge: Judge | None = None) -> int:
    """Run the CLI: judge the traces and write the HTML report.

    Returns the process exit code (0 on success). Pass ``judge`` to
    inject a judge (used by tests); otherwise a default
    :class:`~judgecheck.judges.RelevanceJudge` is built.
    """
    args = _parse_args(argv)
    judge = judge if judge is not None else RelevanceJudge()
    traces = load_jsonl(args.trace_file)
    results = run(traces, judge)
    passes = sum(1 for result in results if result.verdict)
    total = len(results)
    lower, upper = wilson_interval(passes, total)
    report = render_report(
        results, passes=passes, total=total, lower=lower, upper=upper
    )
    Path(args.output).write_text(report, encoding="utf-8")
    if args.json_output is not None:
        json_report = render_json_report(
            [(judge_id_for(judge), type(judge).__name__, results)]
        )
        Path(args.json_output).write_text(json_report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
