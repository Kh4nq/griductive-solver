"""Real backend wiring point. The student classes still report unavailable."""

from griductive.agent.service import StudentLogicAgent
from griductive.benchmark.runner import BenchmarkBackend, QueryRecorder
from griductive.logic.encoder import StudentEncoder
from griductive.sat.solver import StudentDPLL


def build_student_backend(recorder: QueryRecorder, seed: int) -> BenchmarkBackend:
    """Use the seed if a future heuristic needs randomness. Current plans are deterministic.

    Every Agent SAT query, including acceptance checks, must use this wrapped solver.
    No development double is used here.
    """
    encoder = StudentEncoder()
    solver = recorder.wrap(StudentDPLL())
    return BenchmarkBackend(encoder, StudentLogicAgent(encoder, solver))
