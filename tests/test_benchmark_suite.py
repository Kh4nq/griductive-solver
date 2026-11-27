import csv
import json
from pathlib import Path

import pytest

from griductive.benchmark.backends import build_student_backend
from griductive.benchmark.runner import run_benchmark
from griductive.benchmark.suite import DIAGNOSTIC_CASES, LAYOUT_PREVIEWS, PRODUCTION_CASES
from griductive.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_suite_exports_all_cases_with_separate_metrics(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(ROOT)
    assert main(["benchmark-suite", "--output", str(tmp_path)]) == 0
    assert len(json.loads(capsys.readouterr().out)["cases"]) == 13
    rows = json.loads((tmp_path / "suite.json").read_text(encoding="utf-8"))
    with (tmp_path / "suite.csv").open(encoding="utf-8", newline="") as stream:
        csv_rows = list(csv.DictReader(stream))
    assert len(csv_rows) == len(rows) == len(PRODUCTION_CASES + DIAGNOSTIC_CASES + LAYOUT_PREVIEWS)
    assert {row["puzzle"] for row in rows} == set(
        PRODUCTION_CASES + DIAGNOSTIC_CASES + LAYOUT_PREVIEWS
    )

    for row, csv_row in zip(rows, csv_rows, strict=True):
        case_file = tmp_path / row["result_path"]
        result = json.loads(case_file.read_text(encoding="utf-8"))
        assert (case_file.parent / "cnf-steps.csv").is_file()
        assert result["terminal_state"] == row["terminal_state"] == csv_row["terminal_state"]
        assert result["config"]["backend"]["branch_order"] == "False then True"
        if row["suite_group"] != "production":
            continue

        assert result["terminal_state"] == "SOLVED"
        offline = result["offline_validation"]
        assert offline["status"] == "ONE" and offline["uniqueness_sat_calls"] == 2
        assert offline["false_clue_ids"] == [] and offline["unique_solution_matches_labels"]
        assert offline["uniqueness_runtime_seconds"] >= 0
        steps = result["cnf_steps"]
        assert steps[0]["revision"] == 0 and steps[0] == result["initial_cnf"]
        assert row["accepted_steps"] + row["initial_revealed"] == row["board_size"] ** 2
        assert len(steps) == row["accepted_steps"] + 1
        for field in ("primary_variables", "auxiliary_variables", "clauses"):
            maximum = max(step[field] for step in steps)
            assert row[f"peak_{field}"] == maximum == int(csv_row[f"peak_{field}"])

        trace = result["deduction_trace"]
        assert len(trace) == result["accepted_steps"]
        stats = [
            query["result"]["stats"] for item in trace for query in item["reasoning"]["queries"]
        ]
        assert len(stats) == result["sat_calls"] == result["completed_sat_calls"]
        for counter in ("decisions", "propagations", "backtracks"):
            assert result[counter] == sum(call[counter] for call in stats)
        assert result["solver_runtime_seconds"] == pytest.approx(
            sum(call["runtime_seconds"] for call in stats)
        )

    statuses = {Path(row["puzzle"]).stem: row["terminal_state"] for row in rows}
    assert statuses["ambiguous"] == statuses["unique-stuck-3x3"] == "NO_FORCED_MOVE"
    assert statuses["regions-4x4"] == statuses["riverside-preview-5x5"] == "NO_FORCED_MOVE"
    assert statuses["inconsistent"] == "INCONSISTENT"
    assert statuses["invalid-duplicates"] == "ERROR"


def test_real_benchmark_records_time_budget_exhaustion():
    result = run_benchmark(
        ROOT / PRODUCTION_CASES[0],
        backend_factory=build_student_backend,
        timeout_seconds=1e-9,
    )
    assert result["terminal_state"] == "TIMEOUT"
    assert result["accepted_steps"] == result["sat_calls"] == 0
    assert result["initial_cnf"] is None and result["decisions"] is None
