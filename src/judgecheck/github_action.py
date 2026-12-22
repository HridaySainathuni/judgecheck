"""GitHub Action entry point for judgecheck.

The composite action in ``action.yml`` at the repo root runs this
module as ``python -m judgecheck.github_action``. It judges a JSONL
trace file with the default
:class:`~judgecheck.judges.RelevanceJudge` (injectable for tests,
like the CLI), writes the static HTML report, appends a Markdown
summary to the file named by ``GITHUB_STEP_SUMMARY`` when that
environment variable is set, writes ``passes`` / ``total`` /
``pass-rate`` to ``GITHUB_OUTPUT`` when set, and exits 1 when the
pass rate is below the threshold so the workflow step fails.

The threshold is a pass-rate fraction between 0 and 1, and a run
meets it when ``passes / total >= threshold``. An empty trace file
never meets the threshold: zero traces is no evidence, not a pass.
The report, step summary, and outputs are written before the exit
code is decided, so a failing run still leaves its evidence behind.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Mapping, Sequence

from judgecheck.cli import FAIL_LABEL, PASS_LABEL, TraceResult, render_report, run
from judgecheck.ingest import load_jsonl
from judgecheck.judges import Judge, RelevanceJudge
from judgecheck.stats import wilson_interval

DEFAULT_THRESHOLD = 0.8
DEFAULT_REPORT_PATH = "judgecheck-report.html"


def parse_threshold(value: str) -> float:
    """Parse a threshold argument as a fraction between 0 and 1.

    Raises :class:`argparse.ArgumentTypeError` for anything outside
    that range, so argparse reports it and exits 2.
    """
    try:
        threshold = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"threshold must be a number between 0 and 1, got {value!r}"
        ) from None
    if not 0.0 <= threshold <= 1.0:
        raise argparse.ArgumentTypeError(
            f"threshold must be between 0 and 1, got {value!r}"
        )
    return threshold


def pass_rate(passes: int, total: int) -> float:
    """Return ``passes / total``, or 0.0 when there are no traces."""
    if total <= 0:
        return 0.0
    return passes / total


def meets_threshold(passes: int, total: int, threshold: float) -> bool:
    """Return whether the pass rate meets ``threshold``.

    Meeting the threshold exactly counts as meeting it. An empty run
    (``total == 0``) never meets it, even at a threshold of 0.
    """
    if total <= 0:
        return False
    return pass_rate(passes, total) >= threshold


def _escape_cell(text: str) -> str:
    """Escape text for one Markdown table cell."""
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").replace(
        "\r", " "
    )


def format_step_summary(
    results: Sequence[TraceResult],
    *,
    threshold: float,
) -> str:
    """Return the Markdown step summary for one judged run.

    Pure function: no I/O, no LLM calls. The summary states the pass
    rate, the threshold, whether the threshold was met, the Wilson
    95 percent interval, and one row per trace. Trace ids and
    rationales are escaped so trace content cannot break the table.
    """
    total = len(results)
    passes = sum(1 for result in results if result.verdict)
    rate = pass_rate(passes, total)
    lower, upper = wilson_interval(passes, total)
    met = meets_threshold(passes, total, threshold)
    if total == 0:
        outcome = "No traces were judged, so the threshold was not met."
    elif met:
        outcome = "Threshold met."
    else:
        outcome = "Threshold not met."
    rows = "\n".join(
        "| {} | {} | {} |".format(
            _escape_cell(result.trace_id),
            PASS_LABEL if result.verdict else FAIL_LABEL,
            _escape_cell(result.rationale),
        )
        for result in results
    )
    lines = [
        "## judgecheck",
        "",
        f"**{outcome}** Pass rate {rate:.1%} ({passes}/{total}), "
        f"threshold {threshold:.1%}, "
        f"Wilson 95% interval {lower:.3f} - {upper:.3f}.",
        "",
        "| Trace id | Verdict | Rationale |",
        "| --- | --- | --- |",
    ]
    if rows:
        lines.append(rows)
    lines.append("")
    return "\n".join(lines)


def _append_text(path: str, text: str) -> None:
    with Path(path).open("a", encoding="utf-8") as handle:
        handle.write(text)


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="judgecheck-github-action",
        description=(
            "Judge a JSONL trace file, write an HTML report and a "
            "GitHub step summary, and fail below the pass-rate "
            "threshold."
        ),
    )
    parser.add_argument(
        "trace_file",
        help="JSONL file of traces, one trace dict per line",
    )
    parser.add_argument(
        "--threshold",
        type=parse_threshold,
        default=DEFAULT_THRESHOLD,
        help=(
            "minimum pass rate as a fraction between 0 and 1 "
            f"(default {DEFAULT_THRESHOLD})"
        ),
    )
    parser.add_argument(
        "--report",
        default=DEFAULT_REPORT_PATH,
        help=f"path of the HTML report to write (default {DEFAULT_REPORT_PATH})",
    )
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None,
    judge: Judge | None = None,
    environ: Mapping[str, str] | None = None,
) -> int:
    """Run the action entry point and return the exit code.

    Returns 0 when the pass rate meets the threshold and 1 when it
    does not. Pass ``judge`` to inject a judge (used by tests) and
    ``environ`` to supply ``GITHUB_STEP_SUMMARY`` / ``GITHUB_OUTPUT``
    paths without touching the process environment.
    """
    args = _parse_args(argv)
    env = os.environ if environ is None else environ
    judge = judge if judge is not None else RelevanceJudge()
    traces = load_jsonl(args.trace_file)
    results = run(traces, judge)
    passes = sum(1 for result in results if result.verdict)
    total = len(results)
    lower, upper = wilson_interval(passes, total)
    Path(args.report).write_text(
        render_report(results, passes=passes, total=total, lower=lower, upper=upper),
        encoding="utf-8",
    )
    summary_path = env.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        _append_text(
            summary_path,
            format_step_summary(results, threshold=args.threshold),
        )
    output_path = env.get("GITHUB_OUTPUT")
    if output_path:
        _append_text(
            output_path,
            f"passes={passes}\ntotal={total}\n"
            f"pass-rate={pass_rate(passes, total):.4f}\n",
        )
    rate = pass_rate(passes, total)
    print(
        f"judgecheck: {passes}/{total} traces passed "
        f"({rate:.1%}), threshold {args.threshold:.1%}"
    )
    if meets_threshold(passes, total, args.threshold):
        return 0
    print("judgecheck: pass rate is below the threshold")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
