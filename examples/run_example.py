"""Run judgecheck on the sample traces and write an HTML report.

This example runs fully offline: no API key and no network. It uses a
small deterministic sample judge instead of an LLM judge, so anyone can
clone the repo and see a report in one command:

    python examples/run_example.py

The sample judge passes a trace when the output contains at least one
of the ``expected_terms`` listed in that sample trace's metadata. That
is a stand-in for a real judge, not a quality check: it cannot tell a
grounded answer from one that adds invented claims around the right
term. Swap in ``RelevanceJudge`` (which needs ``ANTHROPIC_API_KEY``)
to judge real traces; it follows the same ``Judge`` protocol.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

# Allow running from a fresh clone before `pip install .`.
_SRC = Path(__file__).resolve().parent.parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from judgecheck.cli import main as cli_main  # noqa: E402
from judgecheck.judges import Judgement  # noqa: E402
from judgecheck.records import TraceRecord  # noqa: E402

EXAMPLES_DIR = Path(__file__).resolve().parent
DEFAULT_TRACES = EXAMPLES_DIR / "sample_traces.jsonl"
DEFAULT_REPORT = EXAMPLES_DIR / "sample_report.html"


class SampleKeywordJudge:
    """Deterministic offline judge for the sample traces only.

    Passes when the trace output contains at least one of the sample
    trace's ``expected_terms`` metadata values. An empty output always
    fails, matching the built-in judges.
    """

    def judge(self, trace: TraceRecord) -> Judgement:
        if not trace.output.strip():
            return Judgement(
                verdict=False,
                rationale="Sample judge: output is empty, so it cannot answer.",
            )
        expected = trace.metadata.get("expected_terms") or []
        output = trace.output.lower()
        for term in expected:
            if str(term).lower() in output:
                return Judgement(
                    verdict=True,
                    rationale=(
                        f"Sample judge: output contains expected sample "
                        f"term {term!r}."
                    ),
                )
        return Judgement(
            verdict=False,
            rationale=(
                "Sample judge: output contains none of the expected "
                f"sample terms {list(expected)!r}."
            ),
        )


def main(argv: Sequence[str] | None = None) -> int:
    """Judge the sample traces and write the HTML report.

    Returns the process exit code (0 on success).
    """
    parser = argparse.ArgumentParser(
        description=(
            "Judge the sample traces offline and write an HTML report."
        )
    )
    parser.add_argument(
        "--traces",
        default=str(DEFAULT_TRACES),
        help="JSONL trace file to judge (default: the sample traces)",
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_REPORT),
        help="Path of the HTML report to write",
    )
    args = parser.parse_args(argv)
    exit_code = cli_main(
        [args.traces, args.output], judge=SampleKeywordJudge()
    )
    if exit_code == 0:
        print(f"Wrote sample report to {args.output}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
