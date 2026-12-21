"""Tests for the worked example in examples/.

The sample traces must load through the real JSONL loader, stay
labelled as sample data, and the example script must produce a report
offline, with no API key.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from judgecheck.ingest import load_jsonl

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = REPO_ROOT / "examples"
SAMPLE_TRACES = EXAMPLES_DIR / "sample_traces.jsonl"
RUN_EXAMPLE = EXAMPLES_DIR / "run_example.py"


def test_sample_traces_load_and_are_labelled_sample() -> None:
    records = load_jsonl(SAMPLE_TRACES)

    assert len(records) == 6
    for record in records:
        assert record.trace_id.startswith("sample-")
        assert record.model == "sample-model"
        assert record.metadata["sample"] is True
        assert "sample" in record.metadata["label"]
        assert record.metadata["expected_terms"]


def test_run_example_produces_report_offline(tmp_path: Path) -> None:
    report_path = tmp_path / "sample_report.html"
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}

    result = subprocess.run(
        [sys.executable, str(RUN_EXAMPLE), "--output", str(report_path)],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    html = report_path.read_text(encoding="utf-8")
    assert "Total traces" in html
    assert "sample-001" in html
    assert "sample-006" in html
    assert "PASS" in html
    assert "FAIL" in html
    assert "66.7%" in html
