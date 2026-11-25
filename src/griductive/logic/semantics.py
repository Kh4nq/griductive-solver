"""Direct clue evaluation is owned by LOGIC, separate from the encoder.

Invariants:
- Never calls StudentEncoder or any SAT solver.
- Requires a complete board assignment mapping every cell ID in board_context to a bool.
- Uses domain.regions.resolve_region for all region clues.
"""

from collections.abc import Mapping

from griductive.domain.models import BoardMetadata, Clue, ClueKind, Parity, Verdict
from griductive.domain.regions import resolve_region


def _validate_assignment(assignment: Mapping[str, bool], board_context: BoardMetadata) -> None:
    if not isinstance(assignment, Mapping):
        raise ValueError("Assignment must be a mapping from cell IDs to booleans.")
    expected_ids = set(board_context.cell_ids)
    actual_ids = set(assignment.keys())
    if actual_ids != expected_ids:
        missing = sorted(expected_ids - actual_ids)
        extra = sorted(actual_ids - expected_ids)
        raise ValueError(
            f"Assignment keys must match board cells exactly (missing={missing}, extra={extra})."
        )
    for cell_id, value in assignment.items():
        if type(value) is not bool:
            raise ValueError(f"Assignment value for {cell_id} must be a bool, got {type(value)}.")


class StudentSemanticEvaluator:
    def evaluate(
        self, clue: Clue, assignment: Mapping[str, bool], board_context: BoardMetadata
    ) -> bool:
        """True means the structured clue holds. True assignment values mean Criminal."""
        _validate_assignment(assignment, board_context)
        kind = clue.kind
        if kind == ClueKind.FACT:
            if len(clue.targets) != 1 or clue.status not in (Verdict.CRIMINAL, Verdict.INNOCENT):
                raise ValueError("FACT clue requires one target and a valid status.")
            target = clue.targets[0]
            if target not in assignment:
                raise ValueError(f"FACT clue target {target!r} is not on the board.")
            return assignment[target] is (clue.status == Verdict.CRIMINAL)
        if kind in (ClueKind.SAME, ClueKind.DIFFERENT):
            if len(clue.targets) != 2 or clue.targets[0] == clue.targets[1]:
                raise ValueError(f"{kind} clue requires two distinct targets.")
            a, b = clue.targets
            if a not in assignment or b not in assignment:
                raise ValueError(f"{kind} clue targets {clue.targets!r} must be on the board.")
            return (
                assignment[a] == assignment[b]
                if kind == ClueKind.SAME
                else assignment[a] != assignment[b]
            )
        if kind in (ClueKind.EXACTLY, ClueKind.AT_LEAST, ClueKind.AT_MOST):
            if clue.region is None:
                raise ValueError(f"{kind} clue requires a region.")
            cells = resolve_region(clue.region, board_context)
            if type(clue.k) is not int or not (0 <= clue.k <= len(cells)):
                raise ValueError(f"{kind} clue k must be an int in 0..{len(cells)}.")
            count = sum(1 for cell in cells if assignment[cell])
            if kind == ClueKind.EXACTLY:
                return count == clue.k
            if kind == ClueKind.AT_LEAST:
                return count >= clue.k
            return count <= clue.k
        if kind == ClueKind.PARITY:
            if clue.region is None or clue.parity not in (Parity.EVEN, Parity.ODD):
                raise ValueError("PARITY clue requires a region and EVEN/ODD parity.")
            cells = resolve_region(clue.region, board_context)
            count = sum(1 for cell in cells if assignment[cell])
            return (count % 2 == 0) if clue.parity == Parity.EVEN else (count % 2 == 1)
        raise ValueError(f"Unsupported clue kind: {kind}")
