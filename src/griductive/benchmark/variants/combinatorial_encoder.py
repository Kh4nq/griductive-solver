"""Benchmark-only subset encoding with an explicit per-KB clause budget."""

from itertools import combinations
from math import comb

from griductive.logic.encoder import StudentEncoder, _VarAllocator

CLAUSE_LIMIT = 50_000


class EncodingLimitExceeded(ValueError):
    """The combinatorial encoding would exceed its configured clause budget."""


class CombinatorialEncoder(StudentEncoder):
    """Share clue handling; replace only the cardinality encoding strategy."""

    def __init__(self, clause_limit: int = CLAUSE_LIMIT):
        if type(clause_limit) is not int or clause_limit < 1:
            raise ValueError("Clause limit must be a positive integer.")
        self.clause_limit = clause_limit

    def _at_most(
        self, lits: list[int], k: int, alloc: _VarAllocator, clauses: list[tuple[int, ...]]
    ) -> None:
        # At least k is at most n-k on negated literals. The shared encoder
        # already handles the equivalent unit and single-clause boundary forms.
        additions = comb(len(lits), k + 1)
        if len(clauses) + additions > self.clause_limit:
            raise EncodingLimitExceeded(
                f"Combinatorial cardinality exceeds {self.clause_limit:,} clauses."
            )
        clauses.extend(combinations((-lit for lit in lits), k + 1))

    def encode_public_state(self, state):
        encoded = super().encode_public_state(state)
        if len(encoded.cnf.clauses) > self.clause_limit:
            raise EncodingLimitExceeded(f"Combinatorial KB exceeds {self.clause_limit:,} clauses.")
        return encoded
