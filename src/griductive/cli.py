"""Public inspection, development demos, benchmark exports and the local preview."""

import argparse
import importlib
import json
from dataclasses import asdict
from pathlib import Path

from griductive.application.controller import Controller
from griductive.development.doubles import (
    ScriptedPublicAgent,
    TutorialPreviewAgent,
    tutorial_script,
)
from griductive.development.gui_fixtures import public_scenarios


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Inspect Griductive state or play the local preview."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    play = commands.add_parser("play", help="Open Who Took the Sausages? in Pygame.")
    play.add_argument("--demo", action="store_true", help="Use the scripted 3x3 tutorial.")
    play.add_argument("--window", type=int, nargs=2, metavar=("WIDTH", "HEIGHT"))
    suite = commands.add_parser("benchmark-suite", help="Run real gameplay and offline validation.")
    suite.add_argument("--output", type=Path, default=Path("exports/integration"))
    suite.add_argument("--timeout", type=float, default=30.0)
    suite.add_argument("--uniqueness-timeout", type=float, default=30.0)
    suite.add_argument("--seed", type=int, default=0)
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
        if args.command == "play":
            from griductive.ui.contract import launch, launch_preview

            if args.window and min(args.window) < 1:
                raise ValueError("Window dimensions must be positive.")
            agent = TutorialPreviewAgent() if args.demo else None
            controller = Controller(agent)
            if not args.demo and args.window is None:
                launch(controller)
            else:
                window_size = tuple(args.window) if args.window else None
                launch_preview(controller, demo=args.demo, window_size=window_size)
            return 0
        if args.command == "benchmark-suite":
            from griductive.benchmark.suite import run_suite

            records = run_suite(
                args.output,
                timeout_seconds=args.timeout,
                uniqueness_timeout_seconds=args.uniqueness_timeout,
                seed=args.seed,
            )
            value = {
                "output": str(args.output),
                "cases": [
                    {
                        "puzzle": record["puzzle"],
                        "group": record["suite_group"],
                        "terminal_state": record["terminal_state"],
                        "offline_uniqueness": record["offline_uniqueness"],
                    }
                    for record in records
                ],
            }
        elif args.command == "inspect":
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
            from griductive.benchmark.runner import export_results, run_benchmark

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
