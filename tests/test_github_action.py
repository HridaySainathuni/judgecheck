"""Tests for the GitHub Action entry point and action files.

Everything runs offline: the judge is injected, and the step summary
and outputs go to temporary files standing in for the runner's
``GITHUB_STEP_SUMMARY`` and ``GITHUB_OUTPUT`` files.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pytest

from judgecheck.cli import TraceResult
from judgecheck.github_action import (
    format_step_summary,
    main,
    meets_threshold,
    parse_threshold,
    pass_rate,
)
from judgecheck.judges import Judgement
from judgecheck.records import TraceRecord

REPO_ROOT = Path(__file__).resolve().parent.parent


class _MockJudge:
    """A judge that passes traces whose output contains 'Paris'."""

    def judge(self, trace: TraceRecord) -> Judgement:
        if "Paris" in trace.output:
            return Judgement(verdict=True, rationale="Answers the question.")
        return Judgement(verdict=False, rationale="Does not answer.")


def _results() -> list[TraceResult]:
    return [
        TraceResult(trace_id="trace-1", verdict=True, rationale="Good."),
        TraceResult(trace_id="trace-2", verdict=False, rationale="Off topic."),
        TraceResult(trace_id="trace-3", verdict=True, rationale="Good."),
        TraceResult(trace_id="trace-4", verdict=True, rationale="Good."),
    ]


def _write_traces(tmp_path: Path, outputs: list[str]) -> Path:
    traces_path = tmp_path / "traces.jsonl"
    traces_path.write_text(
        "\n".join(
            json.dumps(
                {
                    "trace_id": f"trace-{index}",
                    "messages": [{"role": "user", "content": "Capital?"}],
                    "output": output,
                }
            )
            for index, output in enumerate(outputs, start=1)
        ),
        encoding="utf-8",
    )
    return traces_path


def test_pass_rate() -> None:
    assert pass_rate(3, 4) == 0.75
    assert pass_rate(0, 4) == 0.0
    assert pass_rate(0, 0) == 0.0


def test_meets_threshold_at_and_above() -> None:
    assert meets_threshold(4, 5, 0.8) is True
    assert meets_threshold(5, 5, 0.8) is True
    assert meets_threshold(0, 5, 0.0) is True


def test_meets_threshold_below() -> None:
    assert meets_threshold(3, 5, 0.8) is False
    assert meets_threshold(79, 100, 0.8) is False


def test_meets_threshold_empty_run_never_meets() -> None:
    assert meets_threshold(0, 0, 0.8) is False
    assert meets_threshold(0, 0, 0.0) is False


def test_parse_threshold_accepts_fractions() -> None:
    assert parse_threshold("0") == 0.0
    assert parse_threshold("0.8") == 0.8
    assert parse_threshold("1") == 1.0


@pytest.mark.parametrize("value", ["-0.1", "1.1", "80", "high", ""])
def test_parse_threshold_rejects_out_of_range(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        parse_threshold(value)


def test_format_step_summary_met() -> None:
    summary = format_step_summary(_results(), threshold=0.75)

    assert summary.startswith("## judgecheck\n")
    assert "**Threshold met.**" in summary
    assert "Pass rate 75.0% (3/4)" in summary
    assert "threshold 75.0%" in summary
    assert "Wilson 95% interval" in summary
    assert "| trace-1 | PASS | Good. |" in summary
    assert "| trace-2 | FAIL | Off topic. |" in summary


def test_format_step_summary_not_met() -> None:
    summary = format_step_summary(_results(), threshold=0.8)

    assert "**Threshold not met.**" in summary
    assert "Pass rate 75.0% (3/4)" in summary
    assert "threshold 80.0%" in summary


def test_format_step_summary_empty() -> None:
    summary = format_step_summary([], threshold=0.8)

    assert "No traces were judged" in summary
    assert "Pass rate 0.0% (0/0)" in summary


def test_format_step_summary_escapes_table_cells() -> None:
    results = [
        TraceResult(
            trace_id="trace|1",
            verdict=False,
            rationale="first line\nsecond | line",
        )
    ]

    summary = format_step_summary(results, threshold=0.8)

    assert "| trace\\|1 | FAIL | first line second \\| line |" in summary


def test_main_meets_threshold_writes_summary_report_and_outputs(
    tmp_path: Path,
) -> None:
    traces_path = _write_traces(
        tmp_path,
        ["Paris is the capital.", "Paris.", "Paris again.", "Soup recipe."],
    )
    report_path = tmp_path / "report.html"
    summary_path = tmp_path / "summary.md"
    output_path = tmp_path / "output.txt"
    summary_path.write_text("earlier step\n", encoding="utf-8")

    exit_code = main(
        [str(traces_path), "--threshold", "0.75", "--report", str(report_path)],
        judge=_MockJudge(),
        environ={
            "GITHUB_STEP_SUMMARY": str(summary_path),
            "GITHUB_OUTPUT": str(output_path),
        },
    )

    assert exit_code == 0
    summary = summary_path.read_text(encoding="utf-8")
    assert summary.startswith("earlier step\n")
    assert "**Threshold met.**" in summary
    assert "Pass rate 75.0% (3/4)" in summary
    assert "trace-4" in report_path.read_text(encoding="utf-8")
    outputs = output_path.read_text(encoding="utf-8")
    assert "passes=3\n" in outputs
    assert "total=4\n" in outputs
    assert "pass-rate=0.7500\n" in outputs


def test_main_below_threshold_fails_but_still_writes_evidence(
    tmp_path: Path,
) -> None:
    traces_path = _write_traces(tmp_path, ["Paris.", "Soup recipe."])
    report_path = tmp_path / "report.html"
    summary_path = tmp_path / "summary.md"
    output_path = tmp_path / "output.txt"

    exit_code = main(
        [str(traces_path), "--threshold", "0.8", "--report", str(report_path)],
        judge=_MockJudge(),
        environ={
            "GITHUB_STEP_SUMMARY": str(summary_path),
            "GITHUB_OUTPUT": str(output_path),
        },
    )

    assert exit_code == 1
    assert "**Threshold not met.**" in summary_path.read_text(encoding="utf-8")
    assert report_path.is_file()
    assert "pass-rate=0.5000\n" in output_path.read_text(encoding="utf-8")


def test_main_without_runner_env_still_runs(tmp_path: Path) -> None:
    traces_path = _write_traces(tmp_path, ["Paris."])
    report_path = tmp_path / "report.html"

    exit_code = main(
        [str(traces_path), "--report", str(report_path)],
        judge=_MockJudge(),
        environ={},
    )

    assert exit_code == 0
    assert report_path.is_file()


def test_main_rejects_threshold_out_of_range(tmp_path: Path) -> None:
    traces_path = _write_traces(tmp_path, ["Paris."])

    with pytest.raises(SystemExit) as excinfo:
        main(
            [str(traces_path), "--threshold", "80"],
            judge=_MockJudge(),
            environ={},
        )

    assert excinfo.value.code == 2


def test_action_yml_is_composite_with_threshold_input() -> None:
    action = (REPO_ROOT / "action.yml").read_text(encoding="utf-8")

    assert "using: composite" in action
    assert "trace-file:" in action
    assert "threshold:" in action
    assert 'default: "0.8"' in action
    assert "anthropic-api-key:" in action
    assert "pass-rate:" in action
    assert "python -m judgecheck.github_action" in action
    assert "github.action_path" in action


def test_example_workflow_uses_action_with_secret() -> None:
    workflow = (
        REPO_ROOT / "examples" / "github-action-workflow.yml"
    ).read_text(encoding="utf-8")

    assert "uses: HridaySainathuni/judgecheck@main" in workflow
    assert "trace-file: traces.jsonl" in workflow
    assert 'threshold: "0.8"' in workflow
    assert "secrets.ANTHROPIC_API_KEY" in workflow
    assert "if: always()" in workflow
