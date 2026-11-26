import csv
import json
import shutil
import subprocess
import sys

import pytest

from griductive.benchmark.runner import (
    BenchmarkBackend,
    QueryRecorder,
    export_results,
    run_benchmark,
)
from griductive.development.doubles import ScriptedPublicAgent, tutorial_script
from griductive.domain.contracts import EncodedKB, ReasoningStatus
from griductive.domain.models import BackendNotReady
from griductive.sat.models import CNF, SATOutcome, SATResult, SolverStats


class SizeOnlyTestEncoder:
    """Size fixture only. This does not encode any clue semantics."""

    def encode_public_state(self, state):
        return EncodedKB(
            CNF(9 + state.accepted_steps, ((1,),) * len(state.known)),
            state.board.primary_variables,
            tuple(c.id for c in state.revealed_clues),
        )


def test_unavailable_exports_use_null_metrics(puzzle_path, tmp_path):
    record = run_benchmark(puzzle_path, seed=17)
    assert record["terminal_state"] == "BACKEND_NOT_READY"
    assert record["sat_calls"] is None
    assert record["final_cnf"] is None
    assert record["peak_cnf"] is None
    assert record["accepted_steps"] == 0
    assert record["seed"] == 17
    assert not record["metrics_available"]
    json_path, csv_path, steps_path = export_results(record, tmp_path)
    assert json.loads(json_path.read_text()) == record
    with csv_path.open(newline="") as stream:
        row = next(csv.DictReader(stream))
    assert row["terminal_state"] == "BACKEND_NOT_READY"
    assert row["sat_calls"] == ""
    assert "python" in row["environment"]
    assert steps_path.read_text().splitlines() == [
        "revision,primary_variables,auxiliary_variables,clauses"
    ]


def test_measurement_plumbing_with_explicit_test_doubles(puzzle_path):
    def factory(recorder, seed):
        assert seed == 8

        class StatsOnlyTestSolver:
            def solve(self, cnf, **kwargs):
                return SATResult(SATOutcome.SAT, (True,), SolverStats(2, 3, 1, 0.01))

        metered = recorder.wrap(StatsOnlyTestSolver())

        class MeasuredPublicDouble(ScriptedPublicAgent):
            def classify_all(self, state, **kwargs):
                metered.solve(CNF(1, ((1,),)))
                return super().classify_all(state, **kwargs)

        return BenchmarkBackend(SizeOnlyTestEncoder(), MeasuredPublicDouble(tutorial_script()))

    record = run_benchmark(puzzle_path, backend_factory=factory, seed=8)
    assert record["terminal_state"] == "SOLVED"
    assert record["accepted_steps"] == 8
    assert len(record["cnf_steps"]) == 9
    assert record["final_cnf"] == {
        "revision": 8,
        "primary_variables": 9,
        "auxiliary_variables": 8,
        "clauses": 9,
    }
    assert record["peak_cnf"]["clauses"] == 9
    assert record["sat_calls"] == record["completed_sat_calls"] == 16
    assert record["decisions"] == 32
    assert record["propagations"] == 48
    assert record["backtracks"] == 16
    assert record["metrics_available"]
    assert record["offline_uniqueness"] == "NOT_RUN"


@pytest.mark.parametrize(
    ("exception", "expected"),
    [
        (RuntimeError("Deliberate backend failure."), "ERROR"),
        (BackendNotReady("Missing encoder."), "BACKEND_NOT_READY"),
    ],
)
def test_backend_failures_are_not_unknown(puzzle_path, exception, expected):
    def factory(recorder, seed):
        raise exception

    record = run_benchmark(puzzle_path, backend_factory=factory)
    assert record["terminal_state"] == expected
    assert record["error"]["type"] == type(exception).__name__
    assert record["decisions"] is None


def test_recorded_solver_exception_has_attempt_count_and_no_invented_stats(puzzle_path):
    def factory(recorder, seed):
        class FailingTestSolver:
            def solve(self, cnf, **kwargs):
                raise ArithmeticError("Deliberate query failure.")

        recorder.wrap(FailingTestSolver()).solve(CNF(0, ()))

    record = run_benchmark(puzzle_path, backend_factory=factory)
    assert record["terminal_state"] == "ERROR"
    assert record["sat_calls"] == 1
    assert record["completed_sat_calls"] == 0
    assert record["decisions"] is None
    assert not record["metrics_available"]


def test_backend_timeout_and_unmetered_double(puzzle_path):
    def factory(recorder, seed):
        return BenchmarkBackend(
            SizeOnlyTestEncoder(), ScriptedPublicAgent(status=ReasoningStatus.TIMEOUT)
        )

    record = run_benchmark(puzzle_path, backend_factory=factory)
    assert record["terminal_state"] == "TIMEOUT"
    assert record["sat_calls"] is None
    assert not record["metrics_available"]
    assert record["final_cnf"]["revision"] == 0


@pytest.mark.parametrize(
    "command", ["inspect", "demo", "gui-fixtures", "benchmark", "benchmark-wired"]
)
def test_cli_without_gui_or_student_algorithms(puzzle_path, command, tmp_path):
    actual_command = "benchmark" if command == "benchmark-wired" else command
    args = [sys.executable, "-m", "griductive.cli", actual_command, str(puzzle_path)]
    if command == "benchmark-wired":
        executable = shutil.which("griductive")
        assert executable is not None
        args = [
            executable,
            "benchmark",
            str(puzzle_path),
            "--backend",
            "griductive.benchmark.backends:build_student_backend",
        ]
    if command.startswith("benchmark"):
        args += ["--output", str(tmp_path)]
    completed = subprocess.run(args, text=True, capture_output=True, check=True)
    value = json.loads(completed.stdout)
    assert "solution" not in completed.stdout
    if command == "inspect":
        assert len(value["revealed_clues"]) == 1
        assert "clue-B1" not in completed.stdout
    elif command == "demo":
        assert value["label"].startswith("DEVELOPMENT DOUBLE")
    elif command == "benchmark":
        assert value["terminal_state"] == "BACKEND_NOT_READY"
    elif command == "benchmark-wired":
        assert value["terminal_state"] == "SOLVED"


def test_recorder_rejects_bad_model():
    class BadTestSolver:
        def solve(self, cnf, **kwargs):
            return SATResult(SATOutcome.SAT, ())

    with pytest.raises(ValueError, match="Boolean"):
        QueryRecorder().wrap(BadTestSolver()).solve(CNF(1, ()))
