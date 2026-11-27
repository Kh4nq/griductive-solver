"""Run E1-E4 on the frozen corpus, with one fresh process per gameplay measurement."""

import argparse
import gzip
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import tracemalloc
from collections import Counter
from dataclasses import asdict, replace
from pathlib import Path
from random import Random
from statistics import median, quantiles

from validate_corpus import ROOT, check_corpus, load_frozen_manifest, write_json

from griductive.application.controller import Controller
from griductive.benchmark.backends import CONFIGURATIONS
from griductive.benchmark.runner import QueryRecorder, run_benchmark, write_summary
from griductive.benchmark.suite import DIAGNOSTIC_CASES, LAYOUT_PREVIEWS, validate_full_clues
from griductive.benchmark.variants.combinatorial_encoder import (
    CLAUSE_LIMIT,
    CombinatorialEncoder,
    EncodingLimitExceeded,
)
from griductive.benchmark.variants.iterative_dpll import IterativeDPLL
from griductive.game.puzzle import parse_clue
from griductive.sat.models import CNF, validate_sat_result
from griductive.sat.solver import StudentDPLL

RUNS = 5
CONFIG_IDS = ("A", "B", "C")
SUMMARY_METRICS = (
    "runtime_seconds",
    "solver_runtime_seconds",
    "gameplay_encoding_seconds",
    "metric_encoding_seconds",
    "sat_calls",
    "completed_sat_calls",
    "conclusive_sat_calls",
    "validated_sat_models",
    "decisions",
    "propagations",
    "backtracks",
    "accepted_steps",
)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def machine():
    memory = None
    cpu = platform.processor()
    if sys.platform == "win32":
        try:
            command = (
                "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
                "$system=Get-CimInstance Win32_ComputerSystem; "
                "$cpu=Get-CimInstance Win32_Processor | Select-Object -First 1; "
                "@{ram=$system.TotalPhysicalMemory;cpu=$cpu.Name}|ConvertTo-Json -Compress"
            )
            data = json.loads(
                subprocess.check_output(
                    ["powershell", "-NoProfile", "-Command", command],
                    encoding="utf-8",
                    timeout=15,
                )
            )
            memory, cpu = data["ram"], data["cpu"].strip()
        except (OSError, subprocess.SubprocessError, KeyError, ValueError):
            pass
    elif sys.platform == "linux":
        memory = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    return {
        "os": platform.platform(),
        "arch": platform.machine(),
        "cpu": cpu or None,
        "logical_cpus": os.cpu_count(),
        "ram_bytes": memory,
        "python": sys.version.split()[0],
        "python_implementation": platform.python_implementation(),
        "recursion_limit": sys.getrecursionlimit(),
        "dependencies": dict(
            sorted(
                (dist.metadata["Name"], dist.version) for dist in importlib.metadata.distributions()
            )
        ),
    }


def statistics(samples):
    if not samples:
        return {"n": 0, "median": None, "iqr": None}
    quartiles = quantiles(samples, n=4, method="inclusive") if len(samples) > 1 else None
    return {
        "n": len(samples),
        "median": median(samples),
        "iqr": quartiles[2] - quartiles[0] if quartiles else None,
    }


def summarize(manifest, runs):
    groups = {(row["id"], key): [] for row in manifest["puzzles"] for key in CONFIG_IDS}
    for run in runs:
        groups[run["case"], run["configuration"]].append(run)
    summaries = []
    for puzzle in manifest["puzzles"]:
        case = puzzle["id"]
        baseline = {row["repeat"]: row for row in groups[case, "A"] if row["mode"] == "timing"}
        for configuration in CONFIG_IDS:
            group = groups[case, configuration]
            timing = [row for row in group if row["mode"] == "timing"]
            successful = [row for row in timing if row["terminal_state"] == "SOLVED"]
            memory = [row for row in group if row["mode"] == "memory"]
            pairs = [(row, baseline[row["repeat"]]) for row in timing if row["repeat"] in baseline]
            solved_pairs = [
                (row, base)
                for row, base in pairs
                if row["terminal_state"] == base["terminal_state"] == "SOLVED"
            ]
            ratios = [
                row["runtime_seconds"] / base["runtime_seconds"]
                for row, base in solved_pairs
                if base["runtime_seconds"] > 0
            ]
            result = {
                "case": case,
                "group": puzzle["group"],
                "design": puzzle["design"],
                "board_size": puzzle["size"],
                "initial_revealed": puzzle["initial_revealed"],
                "configuration": configuration,
                "requested_timing_runs": RUNS,
                "observed_timing_runs": len(timing),
                "solved_timing_runs": len(successful),
                "timing_outcomes": dict(Counter(row["terminal_state"] for row in timing)),
                "memory_outcome": memory[0]["terminal_state"] if memory else None,
                "peak_python_bytes": memory[0].get("peak_python_bytes") if memory else None,
                "same_terminal_outcome_pairs": sum(
                    row["terminal_state"] == other["terminal_state"] for row, other in pairs
                ),
                "same_validated_model_outcome_and_counter_digest_pairs": (
                    sum(
                        row["sat_result_digest"] == other["sat_result_digest"]
                        for row, other in solved_pairs
                    )
                    if configuration == "B"
                    else None
                ),
            }
            for field in SUMMARY_METRICS:
                result[field] = statistics(
                    [row[field] for row in successful if row.get(field) is not None]
                )
            result["paired_wall_ratio_to_A"] = statistics(ratios)
            if successful:
                for scope in ("initial", "final", "peak"):
                    result[f"{scope}_cnf"] = successful[0][f"{scope}_cnf"]
            else:
                for scope in ("initial", "final", "peak"):
                    result[f"{scope}_cnf"] = None
            summaries.append(result)
    return summaries


def flat_summary(row):
    flat = {}
    for key, value in row.items():
        if isinstance(value, dict) and set(value) == {"n", "median", "iqr"}:
            flat.update({f"{key}_{stat}": number for stat, number in value.items()})
        elif key.endswith("_cnf"):
            for field in ("primary_variables", "auxiliary_variables", "clauses"):
                flat[f"{key}_{field}"] = value.get(field) if value is not None else None
        else:
            flat[key] = value
    return flat


def worker(options):
    if options.mode == "memory":
        tracemalloc.start()
    record = run_benchmark(
        options.path,
        backend_factory=CONFIGURATIONS[options.configuration],
        timeout_seconds=options.timeout,
        seed=options.seed,
    )
    record["peak_python_bytes"] = None
    if options.mode == "memory":
        record["peak_python_bytes"] = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
    print(json.dumps(record, separators=(",", ":")))


def collect_run(puzzle, configuration, mode, repeat, timeout, seed):
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--worker",
        puzzle["path"],
        "--configuration",
        configuration,
        "--mode",
        mode,
        "--timeout",
        str(timeout),
        "--seed",
        str(seed),
    ]
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            env={**os.environ, "PYTHONHASHSEED": str(seed)},
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=3 * timeout + 15,
            check=True,
        )
        record = json.loads(result.stdout)
    except (subprocess.SubprocessError, ValueError, OSError) as error:
        record = {
            "terminal_state": (
                "WORKER_TIMEOUT" if isinstance(error, subprocess.TimeoutExpired) else "WORKER_ERROR"
            ),
            "error": {"type": type(error).__name__},
        }
        if isinstance(error, subprocess.CalledProcessError):
            record["error"]["exit_code"] = error.returncode
    return {
        **record,
        "run_id": f"{configuration}/{puzzle['id']}/{mode}/{repeat}",
        "case": puzzle["id"],
        "configuration": configuration,
        "mode": mode,
        "repeat": repeat,
    }


def diagnostics(timeout, seed):
    puzzle_checks = []
    for path in DIAGNOSTIC_CASES + LAYOUT_PREVIEWS:
        record = run_benchmark(
            path, backend_factory=CONFIGURATIONS["A"], timeout_seconds=timeout, seed=seed
        )
        record["offline_validation"] = validate_full_clues(path, timeout_seconds=timeout)
        puzzle_checks.append(record)
    deep = sys.getrecursionlimit() + 50
    chain = CNF(deep * 2, tuple((-variable, variable + 1) for variable in range(1, deep * 2, 2)))
    small = CNF(2, ((1, 2), (1, -2)))
    cases = (
        ("deep_decision_chain", chain, {"timeout_seconds": timeout}),
        ("elapsed_budget", small, {"timeout_seconds": 0}),
        ("cancelled", small, {"timeout_seconds": timeout, "cancelled": lambda: True}),
    )
    synthetic = []
    for label, cnf, options in cases:
        for solver in (StudentDPLL(), IterativeDPLL()):
            result = solver.solve(cnf, **options)
            validate_sat_result(cnf, result)
            synthetic.append(
                {
                    "scope": "synthetic SAT",
                    "case": label,
                    "solver": type(solver).__name__,
                    "variables": cnf.variable_count,
                    "clauses": len(cnf.clauses),
                    "outcome": result.outcome,
                    "complete_model_validated": result.assignment is not None,
                    "stats": asdict(result.stats),
                }
            )
    state = Controller().load_puzzle("puzzles/riverside-pier-5x5.json")
    pending = parse_clue(
        {
            "id": "resource-limit-example",
            "kind": "EXACTLY",
            "k": 12,
            "region": {"kind": "CELLS", "cells": list(state.board.cell_ids)},
        },
        state.board,
    )
    try:
        CombinatorialEncoder().encode_public_state(replace(state, revealed_clues=(pending,)))
        outcome = "ENCODED"
    except EncodingLimitExceeded:
        outcome = "RESOURCE_LIMIT"
    return {
        "puzzles": puzzle_checks,
        "synthetic_sat": synthetic,
        "synthetic_encoding": {
            "case": "exactly 12 of 25",
            "configuration": "C",
            "clause_limit": CLAUSE_LIMIT,
            "outcome": outcome,
        },
    }


def experiment(output, timeout, seed):
    manifest = load_frozen_manifest()
    if git("status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("Commit the reviewed source first and run with a clean working tree.")
    output.mkdir(parents=True, exist_ok=True)
    puzzles = manifest["puzzles"].copy()
    Random(seed).shuffle(puzzles)
    protocol = {
        "source_commit": git("rev-parse", "HEAD"),
        "machine": machine(),
        "seed": seed,
        "python_hash_seed": seed,
        "corpus_hashes": {row["id"]: row["sha256"] for row in puzzles},
        "configurations": {
            key: CONFIGURATIONS[key](QueryRecorder(), seed).configuration for key in CONFIG_IDS
        },
        "case_execution_order": [row["id"] for row in puzzles],
        "order": "configuration A, B, C; fixed case order; five timing then one memory run",
        "isolation": "serial fresh Python process per run",
        "gameplay_timeout_seconds": timeout,
        "process_timeout_seconds": 3 * timeout + 15,
        "uniqueness_timeout_seconds": timeout,
        "raw_timing_runs_requested": len(puzzles) * len(CONFIG_IDS) * RUNS,
        "raw_memory_runs_requested": len(puzzles) * len(CONFIG_IDS),
        "runtime": (
            "Wall includes puzzle load, play, recorder model validation and metric encoding. "
            "Excludes trace projection, output, offline checks and GUI."
        ),
        "memory": "Peak Python-traced allocation for full benchmark call, not process RSS.",
        "aggregation": "Solved timing runs; medians and inclusive quartile IQR. All runs saved.",
    }
    write_json(output / "environment.json", protocol)
    runs = []
    traces = output / "traces"
    traces.mkdir(exist_ok=True)
    with (
        (output / "raw-runs.jsonl").open("w", encoding="utf-8", newline="\n") as raw,
        gzip.open(traces / "deductions.jsonl.gz", "wt", encoding="utf-8", newline="\n") as trace,
    ):
        for configuration in CONFIG_IDS:
            for case in puzzles:
                for mode, count in (("timing", RUNS), ("memory", 1)):
                    for repeat in range(1, count + 1):
                        record = collect_run(case, configuration, mode, repeat, timeout, seed)
                        deduction = record.pop("deduction_trace", None)
                        terminal = record.pop("terminal_trace", None)
                        if deduction is not None:
                            trace.write(
                                json.dumps(
                                    {
                                        "run_id": record["run_id"],
                                        "accepted": deduction,
                                        "terminal": terminal,
                                    },
                                    separators=(",", ":"),
                                )
                                + "\n"
                            )
                        raw.write(json.dumps(record, separators=(",", ":")) + "\n")
                        raw.flush()
                        trace.flush()
                        runs.append(record)
                print(f"{configuration} {case['id']}: {record['terminal_state']}", flush=True)
    protocol["raw_timing_runs_observed"] = sum(row["mode"] == "timing" for row in runs)
    protocol["raw_memory_runs_observed"] = sum(row["mode"] == "memory" for row in runs)
    write_json(output / "environment.json", protocol)
    summaries = summarize(manifest, runs)
    write_json(output / "summary.json", summaries)
    write_summary([flat_summary(row) for row in summaries], output / "summary.csv")
    _, verification = check_corpus(timeout)
    write_json(output / "validation.json", verification)
    write_json(output / "diagnostics.json", diagnostics(timeout, seed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "exports/finalization")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--worker", dest="path", help=argparse.SUPPRESS)
    parser.add_argument("--configuration", choices=CONFIG_IDS, help=argparse.SUPPRESS)
    parser.add_argument("--mode", choices=("timing", "memory"), help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.path:
        worker(options)
    else:
        if not 0 < options.timeout < float("inf") or not 0 <= options.seed <= 4_294_967_295:
            parser.error("Choose a positive finite timeout and a 32-bit nonnegative seed.")
        experiment(options.output, options.timeout, options.seed)


if __name__ == "__main__":
    main()
