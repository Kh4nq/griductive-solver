"""Fast Agent checks. Classes named TestDouble are test-only and prove nothing."""

import ast
from dataclasses import replace
from pathlib import Path

import pytest

from griductive.agent.service import StudentLogicAgent
from griductive.application.controller import Controller
from griductive.domain.contracts import EncodedKB, Move, ReasoningStatus
from griductive.domain.models import (
    BackendNotReady,
    BoardMetadata,
    BoardStatus,
    CellMetadata,
    Classification,
    IntegrationError,
    KnownVerdict,
    PublicState,
    StateToken,
    Verdict,
)
from griductive.game.engine import SubmitStatus
from griductive.logic.encoder import StudentEncoder
from griductive.sat.models import CNF, SATOutcome, SATResult
from griductive.sat.solver import StudentDPLL

ROOT = Path(__file__).resolve().parents[1]
SAT, UNSAT = SATOutcome.SAT, SATOutcome.UNSAT


class FixedCNFEncoderTestDouble:
    """Return a declared formula over the primary variables, whatever the clues say."""

    def __init__(self, clauses=(), *, primary=None, active=()):
        self.clauses = clauses
        self.primary = primary
        self.active = active

    def encode_public_state(self, state):
        primary = self.primary or state.board.primary_variables
        return EncodedKB(CNF(len(primary), self.clauses), primary, self.active)


class ScriptedOutcomeSolverTestDouble:
    """Return declared outcomes in order and record each call."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def solve(self, cnf, *, assumptions=(), timeout_seconds=None, cancelled=None):
        self.calls.append((assumptions, timeout_seconds))
        outcome = self.outcomes.pop(0)
        model = (False,) * cnf.variable_count if outcome == SAT else None
        return SATResult(outcome, model)


def real_agent():
    return StudentLogicAgent(StudentEncoder(), StudentDPLL())


def load_state(relative_path):
    return Controller(real_agent()).load_puzzle(ROOT / relative_path)


def two_cell_state():
    cells = (CellMetadata("A1", "Ann", "Cook"), CellMetadata("B1", "Bob", "Pilot"))
    board = BoardMetadata("two-cell", "Two cells", 2, cells)
    return PublicState(board, StateToken("test", 0), (), (), BoardStatus.ACTIVE, 0)


def queried(batch):
    return [query.assumptions for query in batch.trace.queries]


@pytest.mark.parametrize(
    "agent",
    [
        StudentLogicAgent(),
        StudentLogicAgent(encoder=StudentEncoder()),
        StudentLogicAgent(solver=StudentDPLL()),
    ],
    ids=["neither", "no-solver", "no-encoder"],
)
def test_missing_backend_reports_not_ready_without_trace(agent):
    batch = agent.classify_all(two_cell_state())
    assert batch.status == ReasoningStatus.BACKEND_NOT_READY
    assert batch.cells == ()
    assert batch.trace is None


def test_tutorial_start_forces_only_b1():
    state = load_state("puzzles/tutorial-3x3.json")
    batch = real_agent().classify_all(state)
    assert batch.status == ReasoningStatus.READY
    assert batch.token == state.token
    unknown = ("C1", "A2", "B2", "C2", "A3", "B3", "C3")
    assert [(item.cell_id, item.classification) for item in batch.cells] == [
        ("B1", Classification.CRIMINAL),
        *((cell, Classification.UNKNOWN) for cell in unknown),
    ]
    # Base check, then both polarities of variables 2..9. A1 is already known.
    assert queried(batch) == [(), *((sign * v,) for v in range(2, 10) for sign in (1, -1))]
    assert len(batch.trace.queries) == 17
    assert batch.trace.step == 1
    assert batch.trace.active_clue_ids == ("clue-A1",)


def test_assignment_example_forces_only_b():
    # Section 3.4: (CA or CB) and (not CA or CB) entails CB but says nothing about CA.
    agent = StudentLogicAgent(FixedCNFEncoderTestDouble(((1, 2), (-1, 2))), StudentDPLL())
    batch = agent.classify_all(two_cell_state())
    assert [item.classification for item in batch.cells] == [
        Classification.UNKNOWN,
        Classification.CRIMINAL,
    ]


def test_inconsistent_kb_classifies_nothing_after_one_query():
    agent = StudentLogicAgent(FixedCNFEncoderTestDouble(((1,), (-1,))), StudentDPLL())
    batch = agent.classify_all(two_cell_state())
    assert batch.status == ReasoningStatus.INCONSISTENT
    assert batch.cells == ()
    assert queried(batch) == [()]


@pytest.mark.parametrize(
    ("outcome", "status"),
    [
        (SATOutcome.TIMEOUT, ReasoningStatus.TIMEOUT),
        (SATOutcome.CANCELLED, ReasoningStatus.CANCELLED),
        (SATOutcome.BACKEND_NOT_READY, ReasoningStatus.BACKEND_NOT_READY),
    ],
)
def test_solver_interruption_returns_no_partial_cells(outcome, status):
    solver = ScriptedOutcomeSolverTestDouble(SAT, SAT, outcome)
    batch = StudentLogicAgent(FixedCNFEncoderTestDouble(), solver).classify_all(two_cell_state())
    assert batch.status == status
    assert batch.cells == ()
    assert [query.result.outcome for query in batch.trace.queries] == [SAT, SAT, outcome]


@pytest.mark.parametrize(
    ("options", "status"),
    [
        ({"timeout_seconds": 0}, ReasoningStatus.TIMEOUT),
        ({"cancelled": lambda: True}, ReasoningStatus.CANCELLED),
    ],
)
def test_interrupted_before_work_makes_no_query(options, status):
    solver = ScriptedOutcomeSolverTestDouble()
    agent = StudentLogicAgent(FixedCNFEncoderTestDouble(), solver)
    batch = agent.classify_all(two_cell_state(), **options)
    assert batch.status == status
    assert batch.cells == ()
    assert solver.calls == []
    assert batch.trace.queries == ()


def test_cancellation_between_queries_stops_the_loop():
    solver = ScriptedOutcomeSolverTestDouble(SAT, SAT)
    agent = StudentLogicAgent(FixedCNFEncoderTestDouble(), solver)
    batch = agent.classify_all(two_cell_state(), cancelled=lambda: len(solver.calls) >= 2)
    assert batch.status == ReasoningStatus.CANCELLED
    assert batch.cells == ()
    assert len(batch.trace.queries) == 2


@pytest.mark.parametrize("timeout", [-1, float("nan"), True, "1"])
def test_invalid_timeout_is_rejected(timeout):
    with pytest.raises(ValueError):
        real_agent().classify_all(two_cell_state(), timeout_seconds=timeout)


def test_one_deadline_is_shared_by_all_queries():
    solver = ScriptedOutcomeSolverTestDouble(*[SAT] * 5)
    agent = StudentLogicAgent(FixedCNFEncoderTestDouble(), solver)
    agent.classify_all(two_cell_state(), timeout_seconds=60)
    budgets = [budget for _, budget in solver.calls]
    assert all(0 < budget <= 60 for budget in budgets)
    assert budgets == sorted(budgets, reverse=True)


def test_both_polarities_unsat_is_a_contract_failure():
    solver = ScriptedOutcomeSolverTestDouble(SAT, UNSAT, UNSAT)
    agent = StudentLogicAgent(FixedCNFEncoderTestDouble(), solver)
    with pytest.raises(IntegrationError):
        agent.classify_all(two_cell_state())


def test_unavailable_encoder_reports_not_ready():
    class MissingEncoderTestDouble:
        def encode_public_state(self, state):
            raise BackendNotReady("No encoder.")

    batch = StudentLogicAgent(MissingEncoderTestDouble(), StudentDPLL()).classify_all(
        two_cell_state()
    )
    assert batch.status == ReasoningStatus.BACKEND_NOT_READY
    assert batch.cells == ()
    assert batch.trace.queries == ()


@pytest.mark.parametrize(
    "encoder",
    [
        FixedCNFEncoderTestDouble(primary=(("A1", 2), ("B1", 1))),
        FixedCNFEncoderTestDouble(active=("clue-unrevealed",)),
    ],
    ids=["primary-map", "active-clues"],
)
def test_encoder_contract_violation_raises(encoder):
    with pytest.raises(IntegrationError):
        StudentLogicAgent(encoder, StudentDPLL()).classify_all(two_cell_state())


def test_repeated_calls_are_deterministic():
    state = load_state("puzzles/tutorial-3x3.json")
    agent = real_agent()
    first, second = agent.classify_all(state), agent.classify_all(state)
    assert first.cells == second.cells
    assert queried(first) == queried(second)


def test_next_move_on_the_tutorial_start_is_b1():
    state = load_state("puzzles/tutorial-3x3.json")
    result = real_agent().choose_next(state)
    assert result.status == ReasoningStatus.READY
    assert result.token == state.token
    assert result.move == Move("B1", Verdict.CRIMINAL)
    assert len(result.trace.queries) == 17


def test_no_forced_move_never_guesses():
    result = real_agent().choose_next(load_state("tests/fixtures/ambiguous.json"))
    assert result.status == ReasoningStatus.NO_FORCED_MOVE
    assert result.move is None
    assert len(result.trace.queries) == 17


def test_next_move_ties_break_in_row_major_order():
    # C1 is declared first, but B1 comes first on the board.
    state = replace(load_state("puzzles/tutorial-3x3.json"), known=(), revealed_clues=())
    agent = StudentLogicAgent(FixedCNFEncoderTestDouble(((3,), (-2,))), StudentDPLL())
    assert agent.choose_next(state).move == Move("B1", Verdict.INNOCENT)


def test_next_move_on_a_solved_board_makes_no_query():
    known = (KnownVerdict("A1", Verdict.INNOCENT), KnownVerdict("B1", Verdict.CRIMINAL))
    state = replace(two_cell_state(), known=known, status=BoardStatus.SOLVED)
    solver = ScriptedOutcomeSolverTestDouble()
    result = StudentLogicAgent(FixedCNFEncoderTestDouble(), solver).choose_next(state)
    assert result.status == ReasoningStatus.SOLVED
    assert result.move is None
    assert solver.calls == []


def test_next_move_without_a_backend_reports_not_ready():
    result = StudentLogicAgent().choose_next(two_cell_state())
    assert result.status == ReasoningStatus.BACKEND_NOT_READY
    assert result.move is None
    assert result.trace is None


@pytest.mark.parametrize(
    ("clauses", "options", "status"),
    [
        (((1,), (-1,)), {}, ReasoningStatus.INCONSISTENT),
        ((), {"timeout_seconds": 0}, ReasoningStatus.TIMEOUT),
        ((), {"cancelled": lambda: True}, ReasoningStatus.CANCELLED),
    ],
)
def test_blocked_reasoning_returns_no_move(clauses, options, status):
    agent = StudentLogicAgent(FixedCNFEncoderTestDouble(clauses), StudentDPLL())
    result = agent.choose_next(two_cell_state(), **options)
    assert result.status == status
    assert result.move is None
    assert result.trace is not None


@pytest.mark.parametrize(
    ("cell_id", "verdict", "status"),
    [
        ("C1", Verdict.CRIMINAL, SubmitStatus.NOT_PROVABLE),
        # The stored answer for C1 is INNOCENT. A correct guess is still rejected.
        ("C1", Verdict.INNOCENT, SubmitStatus.NOT_PROVABLE),
        ("B1", Verdict.INNOCENT, SubmitStatus.CONTRADICTED),
    ],
)
def test_controller_rejects_unforced_verdicts_without_revealing(cell_id, verdict, status):
    controller = Controller(real_agent())
    before = controller.load_puzzle(ROOT / "puzzles/tutorial-3x3.json")
    result = controller.submit_verdict(cell_id, verdict)
    assert result.status == status
    assert result.event is None
    assert controller.get_public_state() == before


def test_hint_names_the_forced_cell_without_revealing_it():
    controller = Controller(real_agent())
    before = controller.load_puzzle(ROOT / "puzzles/tutorial-3x3.json")
    hint = controller.request_hint()
    assert hint.status == ReasoningStatus.READY
    assert hint.move == Move("B1", Verdict.CRIMINAL)
    assert controller.get_public_state() == before
    assert controller.get_trace() == ()


def test_reveal_loop_solves_the_tutorial_with_a_complete_trace():
    controller = Controller(real_agent())
    controller.load_puzzle(ROOT / "puzzles/tutorial-3x3.json")
    cells = ("B1", "C1", "A2", "B2", "C2", "A3", "B3", "C3")
    for _ in cells:
        assert controller.solve_one_step().submission.status == SubmitStatus.ACCEPTED
    assert controller.get_public_state().status == BoardStatus.SOLVED

    trace = controller.get_trace()
    verdicts = (Verdict.CRIMINAL, Verdict.INNOCENT) * 4
    assert [(entry.event.known.cell_id, entry.event.known.verdict) for entry in trace] == list(
        zip(cells, verdicts, strict=True)
    )
    for step, entry in enumerate(trace, 1):
        unresolved = len(cells) - step + 1
        assert entry.event.step == entry.reasoning.step == step
        assert len(entry.reasoning.active_clue_ids) == step
        assert entry.event.clue.id not in entry.reasoning.active_clue_ids
        # The Agent's investigation plus the Engine's own re-verification.
        assert len(entry.reasoning.queries) == 2 * (1 + 2 * unresolved)

    finished = controller.solve_one_step()
    assert finished.reasoning.status == ReasoningStatus.SOLVED
    assert finished.submission is None


def test_agent_package_imports_only_public_reasoning_modules():
    allowed = ("griductive.agent.", "griductive.domain.", "griductive.sat.models.")
    files = sorted((ROOT / "src/griductive/agent").glob("*.py"))
    assert files
    for path in files:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0, f"{path.name} uses a relative import"
                names = [f"{node.module}.{alias.name}" for alias in node.names]
            else:
                continue
            for name in names:
                if name.split(".")[0] == "griductive":
                    assert name.startswith(allowed), f"{path.name} imports {name}"
