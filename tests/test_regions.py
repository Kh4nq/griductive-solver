import pytest

from griductive.domain.models import Clue, ClueKind, PuzzleValidationError, Region, RegionKind
from griductive.domain.regions import coordinates, referenced_cells, resolve_region


@pytest.mark.parametrize(
    ("region", "expected"),
    [
        (Region(RegionKind.ROW, row=2), ("A2", "B2", "C2")),
        (Region(RegionKind.COLUMN, column="C"), ("C1", "C2", "C3")),
        (Region(RegionKind.NEIGHBORS, center="A1"), ("B1", "A2", "B2")),
        (Region(RegionKind.NEIGHBORS, center="B1"), ("A1", "C1", "A2", "B2", "C2")),
        (
            Region(RegionKind.NEIGHBORS, center="B2"),
            ("A1", "B1", "C1", "A2", "C2", "A3", "B3", "C3"),
        ),
        (Region(RegionKind.CELLS, cells=("C3", "A1")), ("A1", "C3")),
        (Region(RegionKind.CELLS), ()),
        (
            Region(
                RegionKind.INTERSECTION,
                regions=(Region(RegionKind.ROW, row=1), Region(RegionKind.ROW, row=3)),
            ),
            (),
        ),
        (
            Region(
                RegionKind.INTERSECTION,
                regions=(Region(RegionKind.ROW, row=2), Region(RegionKind.COLUMN, column="B")),
            ),
            ("B2",),
        ),
    ],
)
def test_resolution(puzzle, region, expected):
    assert resolve_region(region, puzzle.board) == expected


@pytest.mark.parametrize(
    "region",
    [
        Region(RegionKind.ROW, row=0),
        Region(RegionKind.ROW, row=True),
        Region(RegionKind.COLUMN, column="d"),
        Region(RegionKind.COLUMN, column="D"),
        Region(RegionKind.NEIGHBORS, center="B0"),
        Region(RegionKind.NEIGHBORS, center="A4"),
        Region(RegionKind.CELLS, cells=("A1", "A1")),
        Region(RegionKind.CELLS, cells=("D1",)),
        Region(RegionKind.ROW, row=1, center="A1"),
        Region(RegionKind.INTERSECTION),
        Region(RegionKind.INTERSECTION, regions=(Region(RegionKind.ROW, row=1),) * 2),
    ],
)
def test_invalid_regions(puzzle, region):
    with pytest.raises(PuzzleValidationError):
        resolve_region(region, puzzle.board)


@pytest.mark.parametrize("cell", ["A01", "a1", "AA1", "A0", "A-1", "A1x", None, 3])
def test_coordinate_validation(cell):
    with pytest.raises(PuzzleValidationError):
        coordinates(cell, 3)


def test_nesting_boundary_and_references(puzzle):
    region = Region(RegionKind.CELLS, cells=("A1",))
    for _ in range(3):
        region = Region(RegionKind.INTERSECTION, regions=(region, Region(RegionKind.ROW, row=1)))
    assert resolve_region(region, puzzle.board) == ("A1",)
    assert referenced_cells(Clue("x", ClueKind.EXACTLY, region=region, k=1), puzzle.board) == (
        "A1",
    )
    with pytest.raises(PuzzleValidationError, match="nesting"):
        resolve_region(
            Region(
                RegionKind.INTERSECTION, regions=(region, Region(RegionKind.COLUMN, column="A"))
            ),
            puzzle.board,
        )
