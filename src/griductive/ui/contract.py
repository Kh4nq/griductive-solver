"""GUI entry point. The default launcher receives only a Controller."""

import os

from griductive.application.controller import Controller


def launch(controller: Controller) -> None:
    """Run the normal preview using the supplied Controller."""
    launch_preview(controller)


def launch_preview(
    controller: Controller, *, demo: bool = False, window_size: tuple[int, int] | None = None
) -> None:
    """Run the local preview with optional Demo labeling and initial window size."""
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    try:
        from griductive.ui.app import run_preview
        from griductive.ui.tabletop.view import SIZE
    except ModuleNotFoundError as error:
        if error.name != "pygame":
            raise
        raise ImportError(
            "Install the preview dependencies with uv sync --extra preview."
        ) from error

    run_preview(controller, demo=demo, window_size=window_size or SIZE)
