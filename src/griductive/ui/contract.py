"""GUI-owned adapter signature. The future GUI receives only a Controller."""

from griductive.application.controller import Controller
from griductive.domain.models import BackendNotReady


def launch(controller: Controller) -> None:
    """TODO(GUI): render public state and route controls through Controller.

    See development.gui_fixtures for public responses without any GUI toolkit.
    Auto Solve schedules solve_one_step calls and stops on blocked results.
    """
    raise BackendNotReady("GUI: implement launch with the team's chosen toolkit.")
