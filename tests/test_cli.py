"""Tests for the CLI and the static HTML report generator."""

from __future__ import annotations

import json
from pathlib import Path

from judgecheck.cli import TraceResult, main, render_report
from judgecheck.judges import Judgement
from judgecheck.records import TraceRecord


class _MockJudge:
    """A judge that passes traces whose output contains 'Paris'."""

    def judge(self, trace: TraceRecord) -> Judgement:
        if "Paris" in trace.output:
            return Judgement(
                verdict=True,
                rationale="The output answers the question.",
            )
        return Judgement(
            verdict=False,
            rationale="The output does not answer the question.",
        )


def _results() -> list[TraceResult]:
    return [
        TraceResult(
            trace_id="trace-1",
            verdict=True,
            rationale="The output answers the question.",
        ),
        TraceResult(
            trace_id="trace-2",
            verdict=False,
            rationale="The output does not answer the question.",
        ),
    ]


def test_render_report_contains_trace_ids_and_verdicts() -> None:
    html = render_report(_results(), passes=1, total=2, lower=0.1, upper=0.9)

    assert "trace-1" in html
    assert "trace-2" in html
    assert "PASS" in html
    assert "FAIL" in html
    assert "The output answers the question." in html
    assert "The output does not answer the question." in html


def test_render_report_contains_summary_table() -> None:
    html = render_report(_results(), passes=1, total=2, lower=0.1, upper=0.9)

    assert "Total traces" in html
    assert "50.0%" in html
    assert "0.100 &ndash; 0.900" in html


def test_render_report_escapes_html_in_rationale() -> None:
    results = [
        TraceResult(trace_id="trace-1", verdict=True, rationale="<b>bold</b>")
    ]
    html = render_report(results, passes=1, total=1, lower=0.5, upper=1.0)

    assert "&lt;b&gt;bold&lt;/b&gt;" in html
    assert "<b>bold</b>" not in html


def test_main_writes_report_with_pass_rate(tmp_path: Path) -> None:
    traces_path = tmp_path / "traces.jsonl"
    traces_path.write_text(
        "\n".join(
            json.dumps(
                {
                    "trace_id": trace_id,
                    "messages": [
                        {"role": "user", "content": "What is the capital?"},
                    ],
                    "output": output,
                }
            )
            for trace_id, output in [
                ("trace-1", "Paris is the capital of France."),
                ("trace-2", "Here is a recipe for soup."),
            ]
        ),
        encoding="utf-8",
    )
    report_path = tmp_path / "report.html"

    exit_code = main([str(traces_path), str(report_path)], judge=_MockJudge())

    assert exit_code == 0
    html = report_path.read_text(encoding="utf-8")
    assert "trace-1" in html
    assert "trace-2" in html
    assert "PASS" in html
    assert "FAIL" in html
    assert "50.0%" in html


def test_build_json_report_matches_dashboard_fixture_shape() -> None:
    from judgecheck.cli import (
        REPORT_SCHEMA,
        REPORT_SCHEMA_VERSION,
        build_json_report,
    )

    fixture_path = (
        Path(__file__).resolve().parents[1]
        / "dashboard"
        / "src"
        / "data"
        / "sample-report.json"
    )
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))

    results = [
        TraceResult(
            trace_id="trace-1",
            verdict=True,
            rationale="The output answers the question.",
            input="What is the capital?",
            output="Paris is the capital of France.",
            model="some-model",
        ),
        TraceResult(
            trace_id="trace-2",
            verdict=False,
            rationale="The output does not answer the question.",
            input="What is the capital?",
            output="Here is a recipe for soup.",
            model=None,
        ),
    ]
    report = build_json_report([("relevance", "RelevanceJudge", results)])

    assert report["schema"] == REPORT_SCHEMA == "judgecheck.report"
    assert report["schema_version"] == REPORT_SCHEMA_VERSION == 1
    # A real export is never labelled sample; the fixture always is.
    assert report["sample"] is False
    assert "label" not in report
    assert fixture["sample"] is True
    assert "sample" in fixture["label"].lower()

    # Same keys as the fixture at every level (minus the sample label).
    assert set(report) == set(fixture) - {"label"}
    judge = report["judges"][0]
    assert set(judge) == set(fixture["judges"][0])
    assert set(judge["summary"]) == set(fixture["judges"][0]["summary"])
    assert set(judge["results"][0]) == set(fixture["judges"][0]["results"][0])

    assert judge["id"] == "relevance"
    assert judge["label"] == "RelevanceJudge"
    assert judge["summary"]["total"] == 2
    assert judge["summary"]["passes"] == 1
    assert judge["summary"]["pass_rate"] == 0.5
    assert len(judge["summary"]["wilson_95"]) == 2
    assert judge["results"][0]["verdict"] == "PASS"
    assert judge["results"][1]["verdict"] == "FAIL"
    assert judge["results"][0]["input"] == "What is the capital?"
    assert judge["results"][0]["output"] == "Paris is the capital of France."
    assert judge["results"][0]["model"] == "some-model"
    assert judge["results"][1]["model"] is None


def test_build_json_report_empty_run_has_no_pass_rate() -> None:
    from judgecheck.cli import build_json_report

    report = build_json_report([("relevance", "RelevanceJudge", [])])

    summary = report["judges"][0]["summary"]
    assert summary["total"] == 0
    assert summary["passes"] == 0
    assert summary["pass_rate"] is None
    assert summary["wilson_95"] == [0.0, 1.0]
    assert report["judges"][0]["results"] == []


def test_judge_id_for_derives_slug_from_class_name() -> None:
    from judgecheck.cli import judge_id_for

    class RelevanceJudge:
        pass

    class SampleKeywordJudge:
        pass

    assert judge_id_for(RelevanceJudge()) == "relevance"  # type: ignore[arg-type]
    assert judge_id_for(SampleKeywordJudge()) == "sample-keyword"  # type: ignore[arg-type]
    assert judge_id_for(_MockJudge()) == "mock"


def test_main_json_flag_writes_dashboard_report(tmp_path: Path) -> None:
    traces_path = tmp_path / "traces.jsonl"
    traces_path.write_text(
        "\n".join(
            json.dumps(
                {
                    "trace_id": trace_id,
                    "messages": [
                        {"role": "system", "content": "Be brief."},
                        {"role": "user", "content": "What is the capital?"},
                    ],
                    "output": output,
                    "model": "some-model",
                }
            )
            for trace_id, output in [
                ("trace-1", "Paris is the capital of France."),
                ("trace-2", "Here is a recipe for soup."),
            ]
        ),
        encoding="utf-8",
    )
    report_path = tmp_path / "report.html"
    json_path = tmp_path / "report.json"

    exit_code = main(
        [str(traces_path), str(report_path), "--json", str(json_path)],
        judge=_MockJudge(),
    )

    assert exit_code == 0
    assert report_path.exists()
    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["schema"] == "judgecheck.report"
    assert report["schema_version"] == 1
    assert report["sample"] is False
    judge = report["judges"][0]
    assert judge["id"] == "mock"
    assert judge["summary"] == {
        "total": 2,
        "passes": 1,
        "pass_rate": 0.5,
        "wilson_95": judge["summary"]["wilson_95"],
    }
    # Input is the last user message, not the system message.
    assert judge["results"][0]["input"] == "What is the capital?"
    assert judge["results"][0]["output"] == "Paris is the capital of France."
    assert judge["results"][0]["model"] == "some-model"
    assert judge["results"][1]["verdict"] == "FAIL"
