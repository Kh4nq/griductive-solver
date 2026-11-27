"""LOGIC entry point. Read docs/tasks/logic.md before implementing.

Encodings:
- Known verdicts & FACT: unit clauses.
- SAME / DIFFERENT: 2-clause equivalence / XOR.
- AT_MOST / AT_LEAST / EXACTLY: boundary shortcuts (k=0, k=1, k=n-1, k=n) and
  Sinz sequential counter (O(n*k) auxiliary variables and clauses).
- PARITY: exact 0/1/2-variable forms and Tseitin XOR chain for n >= 3 (O(n) vars/clauses).
- Auxiliary variable IDs are allocated strictly above N*N (len(board.cells)).
"""

from collections.abc import Callable

from griductive.domain.contracts import EncodedKB
from griductive.domain.models import Clue, ClueKind, Parity, PublicState, Verdict
from griductive.domain.regions import resolve_region
from griductive.sat.models import CNF


class _VarAllocator:
    def __init__(self, start: int) -> None:
        self._next = start

    def alloc(self) -> int:
        var = self._next
        self._next += 1
        return var

    @property
    def max_var(self) -> int:
        return self._next - 1


def _encode_at_most(
    lits: list[int], k: int, alloc: _VarAllocator, clauses: list[tuple[int, ...]]
) -> None:
    n = len(lits)
    if k >= n:
        return
    if k == 0:
        for lit in lits:
            clauses.append((-lit,))
        return
    if k == n - 1:
        clauses.append(tuple(-lit for lit in lits))
        return
    # Sinz sequential counter: s[i][j] (0 <= i < n - 1, 0 <= j < k)
    s = [[alloc.alloc() for _ in range(k)] for _ in range(n - 1)]
    clauses.append((-lits[0], s[0][0]))
    for j in range(1, k):
        clauses.append((-s[0][j],))
    for i in range(1, n - 1):
        clauses.append((-lits[i], s[i][0]))
        clauses.append((-s[i - 1][0], s[i][0]))
        for j in range(1, k):
            clauses.append((-lits[i], -s[i - 1][j - 1], s[i][j]))
            clauses.append((-s[i - 1][j], s[i][j]))
        clauses.append((-lits[i], -s[i - 1][k - 1]))
    clauses.append((-lits[n - 1], -s[n - 2][k - 1]))


_AtMost = Callable[[list[int], int, _VarAllocator, list[tuple[int, ...]]], None]


def _encode_at_least(
    lits: list[int], k: int, alloc: _VarAllocator, clauses: list[tuple[int, ...]], at_most: _AtMost
) -> None:
    n = len(lits)
    if k <= 0:
        return
    if k == n:
        for lit in lits:
            clauses.append((lit,))
        return
    if k == 1:
        clauses.append(tuple(lits))
        return
    at_most([-lit for lit in lits], n - k, alloc, clauses)


def _encode_xor_equiv(out: int, a: int, b: int, clauses: list[tuple[int, ...]]) -> None:
    """Encode out <-> (a XOR b)."""
    clauses.append((-a, -b, -out))
    clauses.append((a, b, -out))
    clauses.append((-a, b, out))
    clauses.append((a, -b, out))


def _encode_parity(
    lits: list[int], parity: Parity, alloc: _VarAllocator, clauses: list[tuple[int, ...]]
) -> None:
    want_odd = parity == Parity.ODD
    n = len(lits)
    if n == 0:
        if want_odd:
            clauses.append(())
        return
    if n == 1:
        clauses.append((lits[0],) if want_odd else (-lits[0],))
        return
    if n == 2:
        a, b = lits
        if want_odd:
            clauses.append((a, b))
            clauses.append((-a, -b))
        else:
            clauses.append((-a, b))
            clauses.append((a, -b))
        return
    prev = alloc.alloc()
    _encode_xor_equiv(prev, lits[0], lits[1], clauses)
    for lit in lits[2:-1]:
        nxt = alloc.alloc()
        _encode_xor_equiv(nxt, prev, lit, clauses)
        prev = nxt
    last = lits[-1]
    if want_odd:
        clauses.append((prev, last))
        clauses.append((-prev, -last))
    else:
        clauses.append((-prev, last))
        clauses.append((prev, -last))


def _encode_clue(
    clue: Clue,
    var_of: dict[str, int],
    state: PublicState,
    alloc: _VarAllocator,
    clauses: list[tuple[int, ...]],
    at_most: _AtMost,
) -> None:
    kind = clue.kind
    if kind == ClueKind.FACT:
        if len(clue.targets) != 1 or clue.status not in (Verdict.CRIMINAL, Verdict.INNOCENT):
            raise ValueError("FACT clue requires one target and a valid status.")
        target = clue.targets[0]
        if target not in var_of:
            raise ValueError(f"FACT clue target {target!r} is not on the board.")
        v = var_of[target]
        clauses.append((v,) if clue.status == Verdict.CRIMINAL else (-v,))
    elif kind in (ClueKind.SAME, ClueKind.DIFFERENT):
        if len(clue.targets) != 2 or clue.targets[0] == clue.targets[1]:
            raise ValueError(f"{kind} clue requires two distinct targets.")
        t0, t1 = clue.targets
        if t0 not in var_of or t1 not in var_of:
            raise ValueError(f"{kind} clue targets {clue.targets!r} must be on the board.")
        a, b = var_of[t0], var_of[t1]
        if kind == ClueKind.SAME:
            clauses.append((-a, b))
            clauses.append((a, -b))
        else:
            clauses.append((a, b))
            clauses.append((-a, -b))
    elif kind in (ClueKind.EXACTLY, ClueKind.AT_LEAST, ClueKind.AT_MOST):
        if clue.region is None:
            raise ValueError(f"{kind} clue requires a region.")
        lits = [var_of[c] for c in resolve_region(clue.region, state.board)]
        if type(clue.k) is not int or not (0 <= clue.k <= len(lits)):
            raise ValueError(f"{kind} clue k must be an int in 0..{len(lits)}.")
        if kind == ClueKind.EXACTLY:
            at_most(lits, clue.k, alloc, clauses)
            _encode_at_least(lits, clue.k, alloc, clauses, at_most)
        elif kind == ClueKind.AT_LEAST:
            _encode_at_least(lits, clue.k, alloc, clauses, at_most)
        else:
            at_most(lits, clue.k, alloc, clauses)
    elif kind == ClueKind.PARITY:
        if clue.region is None or clue.parity not in (Parity.EVEN, Parity.ODD):
            raise ValueError("PARITY clue requires a region and EVEN/ODD parity.")
        lits = [var_of[c] for c in resolve_region(clue.region, state.board)]
        _encode_parity(lits, clue.parity, alloc, clauses)
    else:
        raise ValueError(f"Unsupported clue kind: {kind}")


class StudentEncoder:
    _at_most = staticmethod(_encode_at_most)

    def encode_public_state(self, state: PublicState) -> EncodedKB:
        """Encode active clues and known units; keep auxiliary IDs above N*N."""
        primary = state.board.primary_variables
        var_of = dict(primary)
        alloc = _VarAllocator(len(state.board.cells) + 1)
        clauses: list[tuple[int, ...]] = []

        for known in state.known:
            if known.cell_id not in var_of or known.verdict not in (
                Verdict.CRIMINAL,
                Verdict.INNOCENT,
            ):
                raise ValueError(f"Invalid known verdict entry: {known!r}")
            v = var_of[known.cell_id]
            clauses.append((v,) if known.verdict == Verdict.CRIMINAL else (-v,))

        for clue in state.revealed_clues:
            _encode_clue(clue, var_of, state, alloc, clauses, self._at_most)

        return EncodedKB(
            cnf=CNF(variable_count=alloc.max_var, clauses=tuple(clauses)),
            primary_variables=primary,
            active_clue_ids=tuple(clue.id for clue in state.revealed_clues),
        )
