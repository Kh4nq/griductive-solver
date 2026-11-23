"""Run from the repository root: uv run python examples/public_contracts.py."""

from griductive.agent.service import StudentLogicAgent
from griductive.application.controller import Controller
from griductive.domain.models import BackendNotReady
from griductive.logic.encoder import StudentEncoder
from griductive.logic.semantics import StudentSemanticEvaluator
from griductive.sat.models import CNF
from griductive.sat.solver import StudentDPLL

state = Controller().load_puzzle("puzzles/tutorial-3x3.json")
print("Primary variables:", state.board.primary_variables)
print("Known verdicts:", state.known)
print("Active clue IDs:", tuple(clue.id for clue in state.revealed_clues))
try:
    print("Encoded public KB:", StudentEncoder().encode_public_state(state))
    assignment = dict.fromkeys(state.board.cell_ids, False)
    assignment["B1"] = True
    print(
        "Initial clue truth:",
        StudentSemanticEvaluator().evaluate(state.revealed_clues[0], assignment, state.board),
    )
except BackendNotReady as error:
    print("BACKEND_NOT_READY:", error)
solver = StudentDPLL()
print("SAT example:", solver.solve(CNF(2, ((1, 2), (-1, 2))), assumptions=(-2,)))
agent = StudentLogicAgent(StudentEncoder(), solver)
print("Next move:", agent.choose_next(state))
