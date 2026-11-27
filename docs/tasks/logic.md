# CNF encoding notes

The production implementation is in [encoder.py](../../src/griductive/logic/encoder.py).
It assigns primary IDs in row-major order. Auxiliary IDs start above the primary
range. A known verdict becomes a unit clause. The encoder works from revealed
clues and uses the shared region resolver.

FACT uses a unit clause. SAME and DIFFERENT use equivalence and exclusive-or
clauses. The Sinz Sequential Counter encodes cardinality, with shortcuts for
bounds that require no auxiliary variables. PARITY uses an XOR chain for longer
regions. INTERSECTION uses the resolved overlap of its input regions. See the
[contract](../interfaces.md) and [puzzle format](../puzzle-format.md).

The [combinatorial encoder](../../src/griductive/benchmark/variants/combinatorial_encoder.py)
substitutes clauses over forbidden subsets. Lower bounds use the complement.
It shares primary mapping, clue validation, resolution, parity and known-verdict
units with production. It refuses a KB exceeding 50,000 clauses.

The [independent semantic evaluator](../../src/griductive/logic/semantics.py)
computes truth directly. The [logic tests](../../tests/handoff/test_logic.py)
compare it with CNF satisfiability over every primary assignment of small
boards, allowing any auxiliary assignment. They cover both encoding variants.
