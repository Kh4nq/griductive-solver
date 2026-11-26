"""Wire the real backend with one recorder for all gameplay SAT calls."""

from griductive.agent.service import StudentLogicAgent
from griductive.benchmark.runner import BenchmarkBackend, QueryRecorder
from griductive.logic.encoder import StudentEncoder
from griductive.sat.solver import StudentDPLL


def build_student_backend(recorder: QueryRecorder, seed: int) -> BenchmarkBackend:
    """Use deterministic algorithms with the recorded seed available to other factories.

    Every Agent SAT query, including acceptance checks, must use this wrapped solver.
    No development double is used here.
    """
    encoder = StudentEncoder()
    solver = recorder.wrap(StudentDPLL())
    return BenchmarkBackend(
        encoder,
        StudentLogicAgent(encoder, solver),
        {
            "encoder": "StudentEncoder (sequential counters and XOR chains)",
            "solver": "StudentDPLL (explicit DFS stack)",
            "branch_variable": "smallest unresolved variable ID",
            "branch_order": "False then True",
            "pure_literal_elimination": False,
            "agent": "StudentLogicAgent (row-major, both polarities, verify before reveal)",
        },
    )
