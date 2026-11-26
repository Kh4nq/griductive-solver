"""Local completion history for the case menu."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile


def read_completed(path: Path) -> set[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        completed = data.get("completed") if isinstance(data, dict) else None
        if isinstance(completed, list):
            return {item for item in completed if isinstance(item, str)}
    except (OSError, ValueError):
        pass
    return set()


def write_completed(path: Path, completed: set[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    merged = read_completed(path) | completed
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump({"completed": sorted(merged)}, stream)
            stream.write("\n")
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
