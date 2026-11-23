"""Headless public inspection, explicit development demos and benchmark exports."""

import argparse
import importlib
import json
from dataclasses import asdict
from pathlib import Path

from griductive.application.controller import Controller
from griductive.benchmark.runner import export_results, run_benchmark
from griductive.development.doubles import ScriptedPublicAgent, tutorial_script
from griductive.development.gui_fixtures import public_scenarios


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect public Griductive state without a GUI.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("inspect", "Show only the public initial state."),
        ("demo", "Run a labeled tutorial development double; no SAT reasoning."),
        ("gui-fixtures", "Show public GUI response fixtures using development doubles."),
        ("debug-private", "Explicit private debugging: print every solution and clue."),
        ("benchmark", "Export solve metrics; missing backends return BACKEND_NOT_READY."),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("puzzle", type=Path)
        if name == "benchmark":
            command.add_argument("--output", type=Path, default=Path("exports/benchmark"))
            command.add_argument(
                "--backend", help="Factory as module:function; see docs/benchmark.md."
            )
            command.add_argument("--seed", type=int, default=0)
            command.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            value = asdict(Controller().load_puzzle(args.puzzle))
        elif args.command == "demo":
            controller = Controller(ScriptedPublicAgent(tutorial_script()))
            initial = controller.load_puzzle(args.puzzle)
            step = controller.solve_one_step()
            value = {
                "label": "DEVELOPMENT DOUBLE: no SAT reasoning",
                "initial": asdict(initial),
                "one_step": asdict(step),
                "trace": [asdict(item) for item in controller.get_trace()],
            }
        elif args.command == "gui-fixtures":
            value = public_scenarios(args.puzzle)
        elif args.command == "debug-private":
            from griductive.game.puzzle import load_puzzle

            value = {"label": "PRIVATE DEBUG DATA", "puzzle": asdict(load_puzzle(args.puzzle))}
        else:
            factory = None
            if args.backend:
                module, separator, function = args.backend.partition(":")
                if not separator:
                    raise ValueError("Backend must use module:function syntax.")
                factory = getattr(importlib.import_module(module), function)
            value = run_benchmark(
                args.puzzle, backend_factory=factory, seed=args.seed, timeout_seconds=args.timeout
            )
            export_results(value, args.output)
        print(json.dumps(value, indent=2))
        return 0
    except (OSError, ValueError, ImportError, AttributeError) as error:
        parser.exit(2, f"Error: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
