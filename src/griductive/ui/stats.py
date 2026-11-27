"""Measurements for one Auto Solve run, derived only from public results."""

from dataclasses import dataclass

from griductive.application.controller import StepResult
from griductive.domain.contracts import ReasoningStatus
from griductive.domain.models import BoardStatus
from griductive.game.engine import SubmitStatus
from griductive.sat.models import SATOutcome


@dataclass
class AutoSolveStats:
    solver: str | None
    remaining_at_start: int
    accepted: int = 0
    sat_calls: int = 0
    decisions: int = 0
    propagations: int = 0
    backtracks: int = 0
    sat_seconds: float = 0.0
    reasoning_seconds: float = 0.0
    partial_sat: bool = False
    partial_reasoning: bool = False
    status: str = "Running"

    def record(self, result: StepResult | Exception) -> None:
        if isinstance(result, Exception):
            self.status = "Error"
            self.partial_sat = self.partial_reasoning = True
            return

        if result.runtime_seconds is None:
            self.partial_reasoning = True
        else:
            self.reasoning_seconds += result.runtime_seconds

        reasoning = result.reasoning
        traces = [reasoning.trace]
        if result.submission:
            traces.append(result.submission.trace)
        for trace in traces:
            if trace is None:
                self.partial_sat = True
                continue
            for query in trace.queries:
                if query.result.outcome == SATOutcome.BACKEND_NOT_READY:
                    self.partial_sat = True
                    continue
                work = query.result.stats
                self.sat_calls += 1
                self.decisions += work.decisions
                self.propagations += work.propagations
                self.backtracks += work.backtracks
                self.sat_seconds += work.runtime_seconds

        submission = result.submission
        if submission and submission.status == SubmitStatus.ACCEPTED:
            self.accepted += 1
            if submission.state.status == BoardStatus.SOLVED:
                self.status = "Solved"
        elif submission:
            self.status = submission.status.value.replace("_", " ").capitalize()
        elif reasoning.status != ReasoningStatus.READY:
            self.status = reasoning.status.value.replace("_", " ").capitalize()
