"""Injected-backend solve measurements. No offline uniqueness or GUI timing."""

import csv
import json
import platform
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from hashlib import sha256
from math import isfinite
from pathlib import Path
from time import perf_counter

from griductive import __version__
from griductive.application.controller import Controller
from griductive.benchmark.variants.combinatorial_encoder import EncodingLimitExceeded
from griductive.domain.contracts import CancelCheck, EncodedKB, Encoder, LogicAgent, SATSolver
from griductive.domain.models import BackendNotReady, BoardStatus, PublicState
from griductive.game.engine import SubmitStatus
from griductive.sat.models import CNF, SATOutcome, SATResult, validate_sat_result


@dataclass
class QueryRecorder:
    """One recorder per run. Wrap every backend solver used by the Agent."""

    results: list[SATResult] = field(default_factory=list)
    attempted_calls: int = 0
    gameplay_encoding_seconds: float | None = None

    def wrap_encoder(self, encoder: Encoder) -> Encoder:
        recorder = self

        class MeteredEncoder:
            def encode_public_state(self, state: PublicState) -> EncodedKB:
                started = perf_counter()
                try:
                    return encoder.encode_public_state(state)
                finally:
                    elapsed = perf_counter() - started
                    recorder.gameplay_encoding_seconds = (
                        recorder.gameplay_encoding_seconds or 0.0
                    ) + elapsed

        return MeteredEncoder()

    def wrap(self, solver: SATSolver) -> SATSolver:
        recorder = self

        class MeteredSolver:
            def solve(
                self,
                cnf: CNF,
                *,
                assumptions: tuple[int, ...] = (),
                timeout_seconds: float | None = None,
                cancelled: CancelCheck | None = None,
            ) -> SATResult:
                recorder.attempted_calls += 1
                result = solver.solve(
                    cnf,
                    assumptions=assumptions,
                    timeout_seconds=timeout_seconds,
                    cancelled=cancelled,
                )
                validate_sat_result(cnf, result, assumptions)
                recorder.results.append(result)
                return result

        return MeteredSolver()


@dataclass(frozen=True)
class BenchmarkBackend:
    encoder: Encoder
    agent: LogicAgent
    configuration: dict[str, str | int | bool] = field(default_factory=dict)


BackendFactory = Callable[[QueryRecorder, int], BenchmarkBackend]


def run_benchmark(
    puzzle_path: str | Path,
    *,
    backend_factory: BackendFactory | None = None,
    seed: int = 0,
    timeout_seconds: float = 30.0,
) -> dict:
    """Measure the complete public reveal loop, including Engine re-verification.

    Factory must wire recorder.wrap(solver) into its Agent. Exceptions become ERROR
    records with type/message, never UNKNOWN. Timeouts are cooperative; see docs.
    """
    if not isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("Timeout must be positive and finite.")
    recorder = QueryRecorder()
    record = {
        "schema_version": "1.0",
        "puzzle": str(puzzle_path),
        "puzzle_id": None,
        "board_size": None,
        "initial_revealed": None,
        "seed": seed,
        "config": {
            "timeout_seconds": timeout_seconds,
            "cost_scope": "public solve, including acceptance verification; no uniqueness/GUI",
        },
        "environment": {
            "python": sys.version.split()[0],
            "python_implementation": platform.python_implementation(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "package_version": __version__,
        },
        "terminal_state": "BACKEND_NOT_READY",
        "error": None,
        "accepted_steps": 0,
        "sat_calls": None,
        "completed_sat_calls": None,
        "conclusive_sat_calls": None,
        "validated_sat_models": None,
        "sat_outcomes": None,
        "sat_result_digest": None,
        "decisions": None,
        "propagations": None,
        "backtracks": None,
        "solver_runtime_seconds": None,
        "gameplay_encoding_seconds": None,
        "metric_encoding_seconds": None,
        "runtime_seconds": None,
        "cnf_steps": [],
        "initial_cnf": None,
        "final_cnf": None,
        "peak_cnf": None,
        "offline_uniqueness": "NOT_RUN",
        "metrics_available": False,
        "deduction_trace": [],
        "terminal_trace": None,
    }
    started = perf_counter()
    controller = None
    backend = None
    try:
        backend = backend_factory(recorder, seed) if backend_factory else None
        if backend:
            record["config"]["backend"] = backend.configuration
        controller = Controller(backend.agent if backend else None)
        state = controller.load_puzzle(puzzle_path)
        record["puzzle_id"] = state.board.puzzle_id
        record["board_size"] = state.board.size
        record["initial_revealed"] = len(state.known)
        if backend:
            while True:
                if perf_counter() - started >= timeout_seconds:
                    record["terminal_state"] = "TIMEOUT"
                    break
                encoding_started = perf_counter()
                try:
                    encoded = backend.encoder.encode_public_state(state)
                finally:
                    record["metric_encoding_seconds"] = (
                        record["metric_encoding_seconds"] or 0.0
                    ) + (perf_counter() - encoding_started)
                size = {
                    "revision": state.token.revision,
                    "primary_variables": len(encoded.primary_variables),
                    "auxiliary_variables": encoded.cnf.variable_count
                    - len(encoded.primary_variables),
                    "clauses": len(encoded.cnf.clauses),
                }
                if encoded.primary_variables != state.board.primary_variables:
                    raise ValueError("Benchmark encoding has an invalid primary variable map.")
                if size["auxiliary_variables"] < 0:
                    raise ValueError("CNF variable count is smaller than the primary count.")
                record["cnf_steps"].append(size)
                if state.token.revision == 0:
                    record["initial_cnf"] = size
                record["final_cnf"] = size
                if state.status == BoardStatus.SOLVED:
                    record["terminal_state"] = "SOLVED"
                    break
                remaining = timeout_seconds - (perf_counter() - started)
                step = controller.solve_one_step(timeout_seconds=max(0.0, remaining))
                if step.submission is None or step.submission.status != SubmitStatus.ACCEPTED:
                    record["terminal_trace"] = {
                        "investigation": step.reasoning.trace,
                        "verification": step.submission.trace if step.submission else None,
                    }
                    record["terminal_state"] = (
                        step.submission.status.value
                        if step.submission
                        else step.reasoning.status.value
                    )
                    break
                state = controller.get_public_state()
            if any(item.outcome == SATOutcome.BACKEND_NOT_READY for item in recorder.results):
                record["terminal_state"] = "BACKEND_NOT_READY"
            elif (
                record["terminal_state"] != "BACKEND_NOT_READY"
                and recorder.attempted_calls
                and len(recorder.results) == recorder.attempted_calls
            ):
                record["metrics_available"] = True
    except EncodingLimitExceeded as error:
        record["terminal_state"] = "RESOURCE_LIMIT"
        record["error"] = {"type": type(error).__name__, "message": str(error)}
    except BackendNotReady as error:
        record["terminal_state"] = "BACKEND_NOT_READY"
        record["error"] = {"type": type(error).__name__, "message": str(error)}
    except Exception as error:
        record["terminal_state"] = "ERROR"
        record["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        record["runtime_seconds"] = perf_counter() - started
        if record["terminal_trace"] is not None:
            record["terminal_trace"] = {
                name: asdict(trace) if trace else None
                for name, trace in record["terminal_trace"].items()
            }
        if controller is not None:
            record["deduction_trace"] = [asdict(entry) for entry in controller.get_trace()]
            try:
                record["accepted_steps"] = controller.get_public_state().accepted_steps
            except ValueError:
                pass  # A failed initial load has no board state.
        if record["cnf_steps"]:
            record["peak_cnf"] = {
                name: max(row[name] for row in record["cnf_steps"])
                for name in ("primary_variables", "auxiliary_variables", "clauses")
            }
        if recorder.attempted_calls or (backend and backend.configuration):
            record["sat_calls"] = recorder.attempted_calls
            record["completed_sat_calls"] = len(recorder.results)
            record["gameplay_encoding_seconds"] = recorder.gameplay_encoding_seconds
            measured = [
                item for item in recorder.results if item.outcome != SATOutcome.BACKEND_NOT_READY
            ]
            if measured or record["sat_calls"] == 0:
                outcomes = {}
                digest = sha256()
                for item in measured:
                    outcomes[item.outcome.value] = outcomes.get(item.outcome.value, 0) + 1
                    stats = item.stats
                    digest.update(
                        repr(
                            (
                                item.outcome.value,
                                item.assignment,
                                stats.decisions,
                                stats.propagations,
                                stats.backtracks,
                            )
                        ).encode("ascii")
                    )
                record["sat_outcomes"] = outcomes
                record["sat_result_digest"] = digest.hexdigest()
                record["validated_sat_models"] = outcomes.get("SAT", 0)
                record["conclusive_sat_calls"] = outcomes.get("SAT", 0) + outcomes.get("UNSAT", 0)
            if measured:
                for name in ("decisions", "propagations", "backtracks", "runtime_seconds"):
                    key = "solver_runtime_seconds" if name == "runtime_seconds" else name
                    record[key] = sum(getattr(item.stats, name) for item in measured)
    return record


def export_results(record: dict, output_dir: str | Path) -> tuple[Path, Path, Path]:
    """Write a JSON record, a summary CSV and a per-state CNF CSV."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path, csv_path, steps_path = (
        output / name for name in ("result.json", "summary.csv", "cnf-steps.csv")
    )
    json_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    write_summary([summary_record(record)], csv_path)
    with steps_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=["revision", "primary_variables", "auxiliary_variables", "clauses"]
        )
        writer.writeheader()
        writer.writerows(record["cnf_steps"])
    return json_path, csv_path, steps_path


def summary_record(record: dict) -> dict:
    summary = {
        key: value
        for key, value in record.items()
        if key not in ("cnf_steps", "deduction_trace", "terminal_trace")
    }
    for scope in ("initial", "final", "peak"):
        counts = record[f"{scope}_cnf"] or {}
        for name in ("primary_variables", "auxiliary_variables", "clauses"):
            summary[f"{scope}_{name}"] = counts.get(name)
    return summary


def write_summary(rows: list[dict], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: json.dumps(value) if isinstance(value, (dict, list)) else value
                    for key, value in row.items()
                }
            )
