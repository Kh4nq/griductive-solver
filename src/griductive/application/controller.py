"""Toolkit-neutral GUI entry point. Workers receive a snapshot and a cancel check."""

from dataclasses import dataclass, replace
from pathlib import Path
from threading import Event, RLock
from time import perf_counter

from griductive.domain.contracts import (
    Encoder,
    LogicAgent,
    Move,
    NextMoveResult,
    ReasoningStatus,
    ReasoningTrace,
    SATQuery,
)
from griductive.domain.models import (
    BoardStatus,
    IntegrationError,
    KnownVerdict,
    PublicState,
    StateToken,
    Verdict,
)
from griductive.domain.regions import referenced_cells
from griductive.game.engine import GameEngine, RevealEvent, SubmitResult, SubmitStatus
from griductive.game.puzzle import load_puzzle
from griductive.sat.models import SATOutcome


@dataclass(frozen=True)
class ReasoningWork:
    state: PublicState
    cancellation: Event

    def cancelled(self) -> bool:
        return self.cancellation.is_set()


@dataclass(frozen=True)
class TraceEntry:
    """Only an accepted Engine event may supply newly revealed clue content."""

    event: RevealEvent
    reasoning: ReasoningTrace | None


@dataclass(frozen=True)
class StepResult:
    reasoning: NextMoveResult
    submission: SubmitResult | None = None
    runtime_seconds: float | None = None


@dataclass(frozen=True)
class KnowledgeCounts:
    primary_variables: int
    auxiliary_variables: int
    clauses: int
    active_clues: int


@dataclass(frozen=True)
class HintEvidence:
    token: StateToken
    status: ReasoningStatus
    move: Move | None = None
    clue_ids: tuple[str, ...] = ()
    known: tuple[KnownVerdict, ...] = ()
    full_public_evidence: bool = False


def _proves_move(queries: tuple[SATQuery, ...], negated: int) -> bool:
    return bool(
        queries
        and queries[0].assumptions == ()
        and queries[0].result.outcome == SATOutcome.SAT
        and any(
            query.assumptions == (negated,) and query.result.outcome == SATOutcome.UNSAT
            for query in queries[1:]
        )
    )


class Controller:
    def __init__(
        self,
        agent: LogicAgent | None = None,
        *,
        encoder: Encoder | None = None,
        solver_name: str | None = None,
    ):
        if agent is None:
            from griductive.agent.service import StudentLogicAgent
            from griductive.logic.encoder import StudentEncoder
            from griductive.sat.solver import StudentDPLL

            encoder = encoder if encoder is not None else StudentEncoder()
            agent = StudentLogicAgent(encoder, StudentDPLL())
            solver_name = "Recursive DPLL"
        self.solver_name = solver_name
        self._encoder = encoder
        self._agent = agent
        self._engine: GameEngine | None = None
        self._lock = RLock()
        self._pending: ReasoningWork | None = None
        self._trace: tuple[TraceEntry, ...] = ()

    def _require_engine(self) -> GameEngine:
        if self._engine is None:
            raise ValueError("Load a puzzle first.")
        return self._engine

    def cancel_pending_work(self) -> None:
        with self._lock:
            if self._pending is not None:
                self._pending.cancellation.set()
                self._pending = None

    def load_puzzle(self, path: str | Path) -> PublicState:
        """Parse before replacement. A failed load leaves the current game unchanged."""
        puzzle = load_puzzle(path)
        with self._lock:
            self.cancel_pending_work()
            self._engine = GameEngine(puzzle, self._agent)
            self._trace = ()
            return self.get_public_state()

    def get_public_state(self) -> PublicState:
        with self._lock:
            return self._require_engine().get_public_state()

    def restart(self) -> PublicState:
        with self._lock:
            self.cancel_pending_work()
            self._trace = ()
            return self._require_engine().restart()

    def knowledge_counts(self, state: PublicState) -> KnowledgeCounts | None:
        """Measure a public snapshot. Call once per board revision, outside the render loop."""
        if self._encoder is None:
            return None
        encoded = self._encoder.encode_public_state(state)
        primary = len(encoded.primary_variables)
        return KnowledgeCounts(
            primary,
            encoded.cnf.variable_count - primary,
            len(encoded.cnf.clauses),
            len(encoded.active_clue_ids),
        )

    def get_trace(self) -> tuple[TraceEntry, ...]:
        with self._lock:
            return self._trace

    def get_clue_cells(self, revealed_clue_id: str) -> tuple[str, ...]:
        state = self.get_public_state()
        for clue in state.revealed_clues:
            if clue.id == revealed_clue_id:
                return referenced_cells(clue, state.board)
        raise ValueError("Select a revealed clue ID.")

    def submit_verdict(
        self,
        cell_id: str,
        verdict: Verdict,
        *,
        expected: StateToken | None = None,
        timeout_seconds: float | None = None,
        work: ReasoningWork | None = None,
    ) -> SubmitResult:
        with self._lock:
            engine = self._require_engine()
            token = expected or (work.state.token if work else engine.get_public_state().token)
        result = engine.submit_verdict(
            cell_id,
            verdict,
            expected=token,
            timeout_seconds=timeout_seconds,
            cancelled=work.cancelled if work else None,
        )
        with self._lock:
            if engine is not self._engine:
                return SubmitResult(
                    SubmitStatus.STALE, self.get_public_state(), "A different puzzle was loaded."
                )
            # A restart may occur after Engine acceptance and before this lock.
            if result.event and self.get_public_state().token.session == result.event.after.session:
                entries = (*self._trace, TraceEntry(result.event, result.trace))
                self._trace = tuple(sorted(entries, key=lambda entry: entry.event.step))
            elif result.event:
                return SubmitResult(
                    SubmitStatus.STALE,
                    self.get_public_state(),
                    "The board changed after reasoning.",
                )
            return result

    def prepare_reasoning(self) -> ReasoningWork:
        """Call on the GUI thread; pass the returned work to a background hint/step call."""
        with self._lock:
            self.cancel_pending_work()
            self._pending = ReasoningWork(self.get_public_state(), Event())
            return self._pending

    def request_hint(
        self, *, work: ReasoningWork | None = None, timeout_seconds: float | None = None
    ) -> NextMoveResult:
        work = work or self.prepare_reasoning()
        if work.state.token != self.get_public_state().token:
            return NextMoveResult(work.state.token, ReasoningStatus.STALE)
        if work.cancelled():
            return NextMoveResult(work.state.token, ReasoningStatus.CANCELLED)
        if work.state.status == BoardStatus.SOLVED:
            return NextMoveResult(work.state.token, ReasoningStatus.SOLVED)
        result = self._agent.choose_next(
            work.state, timeout_seconds=timeout_seconds, cancelled=work.cancelled
        )
        if work.state.token != self.get_public_state().token:
            return NextMoveResult(work.state.token, ReasoningStatus.STALE)
        if result.token != work.state.token:
            raise IntegrationError("Hint has the wrong state token.")
        if result.status == ReasoningStatus.READY:
            known = {item.cell_id for item in work.state.known}
            if (
                result.move is None
                or result.move.cell_id not in work.state.board.cell_ids
                or result.move.cell_id in known
                or not isinstance(result.move.verdict, Verdict)
            ):
                raise IntegrationError("A ready hint needs an unresolved cell and a verdict.")
        elif result.move is not None:
            raise IntegrationError("A blocked hint must not include a move.")
        if result.trace and (
            result.trace.active_clue_ids != tuple(clue.id for clue in work.state.revealed_clues)
            or result.trace.step != work.state.accepted_steps + 1
        ):
            raise IntegrationError("Hint trace context must match public state.")
        if work.cancelled():
            return NextMoveResult(work.state.token, ReasoningStatus.CANCELLED, trace=result.trace)
        return result

    def solve_one_step(
        self, *, work: ReasoningWork | None = None, timeout_seconds: float | None = None
    ) -> StepResult:
        """Investigate and apply at most one move. Schedule the next step in the GUI."""
        started = perf_counter()
        work = work or self.prepare_reasoning()
        result = self.request_hint(work=work, timeout_seconds=timeout_seconds)
        elapsed = perf_counter() - started
        if result.status != ReasoningStatus.READY:
            return StepResult(result, runtime_seconds=elapsed)
        remaining = None if timeout_seconds is None else max(0.0, timeout_seconds - elapsed)
        if remaining == 0:
            return StepResult(
                NextMoveResult(result.token, ReasoningStatus.TIMEOUT, trace=result.trace),
                runtime_seconds=elapsed,
            )
        submission = self.submit_verdict(
            result.move.cell_id,
            result.move.verdict,
            expected=result.token,
            work=work,
            timeout_seconds=remaining,
        )
        # Keep investigation and re-verification queries, but attach the reveal only once.
        if submission.event and result.trace:
            combined = ReasoningTrace(
                result.trace.step,
                result.trace.active_clue_ids,
                result.trace.queries + (submission.trace.queries if submission.trace else ()),
            )
            with self._lock:
                self._trace = tuple(
                    TraceEntry(entry.event, combined) if entry.event == submission.event else entry
                    for entry in self._trace
                )
        return StepResult(result, submission, perf_counter() - started)

    def request_hint_evidence(
        self, *, work: ReasoningWork | None = None, timeout_seconds: float = 5.0
    ) -> HintEvidence:
        """Prove a hint and shrink its evidence within a shared, bounded budget."""
        work = work or self.prepare_reasoning()
        deadline = perf_counter() + timeout_seconds
        next_move = self.request_hint(work=work, timeout_seconds=timeout_seconds)
        state = work.state
        if next_move.status != ReasoningStatus.READY:
            return HintEvidence(state.token, next_move.status)
        explain = getattr(self._agent, "explain_move", None)
        if explain is None:
            return HintEvidence(state.token, ReasoningStatus.BACKEND_NOT_READY)

        move = next_move.move
        explanation = explain(
            state,
            move,
            timeout_seconds=max(0.0, min(1.5, deadline - perf_counter())),
            cancelled=work.cancelled,
        )
        if explanation.token != state.token:
            raise IntegrationError("Hint evidence has the wrong state token.")
        full = False
        known = state.known
        if explanation.status == ReasoningStatus.READY:
            clue_ids = explanation.supporting_clue_ids
            public_clues = {clue.id: clue for clue in state.revealed_clues}
            if (
                explanation.move != move
                or len(set(clue_ids)) != len(clue_ids)
                or not set(clue_ids) <= public_clues.keys()
            ):
                raise IntegrationError("Hint evidence must reference distinct revealed clues.")
            reduced = replace(state, revealed_clues=tuple(public_clues[key] for key in clue_ids))
            # Keeping a verdict is safe when the reduced knowledge cannot be checked in time.
            prune_deadline = min(deadline, perf_counter() + 0.5)
            for verdict in state.known:
                remaining = prune_deadline - perf_counter()
                if remaining <= 0 or work.cancelled():
                    break
                candidate = tuple(item for item in known if item != verdict)
                trial = explain(
                    replace(reduced, known=candidate),
                    move,
                    timeout_seconds=remaining,
                    cancelled=work.cancelled,
                )
                if trial.status == ReasoningStatus.READY and trial.move == move:
                    known = candidate
                elif trial.status == ReasoningStatus.TIMEOUT:
                    break
        elif explanation.status == ReasoningStatus.TIMEOUT:
            variable = dict(state.board.primary_variables)[move.cell_id]
            negated = -variable if move.verdict == Verdict.CRIMINAL else variable
            original_queries = next_move.trace.queries if next_move.trace else ()
            if not (
                _proves_move(original_queries, negated)
                or _proves_move(explanation.queries[:2], negated)
            ):
                return HintEvidence(state.token, ReasoningStatus.TIMEOUT)
            # The full public proof succeeded, but the smaller evidence set did not finish.
            full = True
            clue_ids = tuple(clue.id for clue in state.revealed_clues)
        else:
            return HintEvidence(state.token, explanation.status)
        if state.token != self.get_public_state().token:
            return HintEvidence(state.token, ReasoningStatus.STALE)
        if work.cancelled():
            return HintEvidence(state.token, ReasoningStatus.CANCELLED)
        return HintEvidence(state.token, ReasoningStatus.READY, move, clue_ids, known, full)
