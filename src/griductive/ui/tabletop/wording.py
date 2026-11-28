"""Clue wording and chips exactly as the Tabletop mockup writes them."""

from griductive.domain.models import Clue, ClueKind, Region, RegionKind


def _names(ids, names: dict[str, str]) -> str:
    text = ", ".join(names[cell] for cell in ids)
    head, sep, tail = text.rpartition(", ")
    return f"{head} and {tail}" if sep else text


def _region(region: Region, names: dict[str, str]) -> str:
    match region.kind:
        case RegionKind.ROW:
            return f"row {region.row}"
        case RegionKind.COLUMN:
            return f"column {region.column}"
        case RegionKind.NEIGHBORS:
            return f"the dogs around {names[region.center]}"
        case RegionKind.CELLS:
            return _names(region.cells, names)
        case RegionKind.INTERSECTION:
            return "the overlap of " + " and ".join(_region(r, names) for r in region.regions)
    raise ValueError("Unsupported region.")


def clue_text(clue: Clue, names: dict[str, str]) -> str:
    """The clue as the mockup phrases it; an explicit puzzle text wins."""
    if clue.text:
        return clue.text
    match clue.kind:
        case ClueKind.FACT:
            return f"{names[clue.targets[0]]} is {clue.status.value.lower()}."
        case ClueKind.SAME | ClueKind.DIFFERENT:
            first, second = (names[cell] for cell in clue.targets)
            relation = "the same verdict" if clue.kind == ClueKind.SAME else "different verdicts"
            return f"{first} and {second} have {relation}."
        case ClueKind.PARITY:
            return (
                f"An {clue.parity.value.lower()} number of criminals among "
                f"{_region(clue.region, names)}."
            )
    region = clue.region
    if region.kind == RegionKind.CELLS:
        where = f"among {_region(region, names)}"
    elif region.kind == RegionKind.NEIGHBORS:
        where = f"around {names[region.center]}"
    else:
        where = f"in {_region(region, names)}"
    if clue.k == 0 and clue.kind != ClueKind.AT_LEAST:
        return f"No criminals {where}."
    quantity = {
        ClueKind.EXACTLY: "Exactly",
        ClueKind.AT_LEAST: "At least",
        ClueKind.AT_MOST: "At most",
    }[clue.kind]
    return f"{quantity} {clue.k} criminal{'' if clue.k == 1 else 's'} {where}."


def chip(clue: Clue) -> str:
    match clue.kind:
        case ClueKind.FACT:
            return "C" if clue.status.value == "CRIMINAL" else "I"
        case ClueKind.SAME:
            return "="
        case ClueKind.DIFFERENT:
            return "≠"
        case ClueKind.EXACTLY:
            return str(clue.k)
        case ClueKind.AT_LEAST:
            return f"≥{clue.k}"
        case ClueKind.AT_MOST:
            return f"≤{clue.k}"
        case ClueKind.PARITY:
            return "even" if clue.parity.value == "EVEN" else "odd"
    return "?"


def tab_chip(clue: Clue) -> str:
    """The chip shown inside an open card's tab, where parity is shortened to E or O."""
    value = chip(clue)
    return {"even": "E", "odd": "O"}.get(value, value)
