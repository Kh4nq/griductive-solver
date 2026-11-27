"""Wire each comparison into the public deduction loop."""

from griductive.agent.service import StudentLogicAgent
from griductive.benchmark.runner import BenchmarkBackend, QueryRecorder
from griductive.benchmark.variants.combinatorial_encoder import CLAUSE_LIMIT, CombinatorialEncoder
from griductive.benchmark.variants.iterative_dpll import IterativeDPLL
from griductive.logic.encoder import StudentEncoder
from griductive.sat.solver import StudentDPLL


def _build_backend(recorder: QueryRecorder, configuration: str) -> BenchmarkBackend:
    encoder = CombinatorialEncoder() if configuration == "C" else StudentEncoder()
    solver = IterativeDPLL() if configuration == "B" else StudentDPLL()
    settings = {
        "configuration": configuration,
        "encoder": (
            "Combinatorial subsets and XOR chains"
            if configuration == "C"
            else "Sinz Sequential Counter and XOR chains"
        ),
        "solver": "Iterative DPLL" if configuration == "B" else "Recursive DPLL",
        "branch_variable": "smallest unresolved variable ID",
        "branch_order": "False then True",
        "pure_literal_elimination": False,
        "agent": "StudentLogicAgent (row-major, both polarities, verify before reveal)",
    }
    if configuration == "C":
        settings["combinatorial_clause_limit"] = CLAUSE_LIMIT
    return BenchmarkBackend(
        encoder,
        StudentLogicAgent(recorder.wrap_encoder(encoder), recorder.wrap(solver)),
        settings,
    )


def build_student_backend(recorder: QueryRecorder, seed: int) -> BenchmarkBackend:
    """Configuration A. The deterministic components do not use the seed."""
    return _build_backend(recorder, "A")


def build_iterative_backend(recorder: QueryRecorder, seed: int) -> BenchmarkBackend:
    """Configuration B changes only the DPLL search implementation."""
    return _build_backend(recorder, "B")


def build_combinatorial_backend(recorder: QueryRecorder, seed: int) -> BenchmarkBackend:
    """Configuration C changes only the cardinality encoding."""
    return _build_backend(recorder, "C")


CONFIGURATIONS = {
    "A": build_student_backend,
    "B": build_iterative_backend,
    "C": build_combinatorial_backend,
}
