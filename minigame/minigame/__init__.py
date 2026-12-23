"""Games while a job runs: the results change to a game while a save or a fetch runs,
its progress the job's, and change back when it ends.

All of it is in the app (``web/``): a "Games" results view with a catalogue -- a point
other extensions add games to -- and two games of its own: Progress Runner for long
jobs, Stop at the Edge for short ones. Settings > Games turns the switching off.
"""

from __future__ import annotations

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Games while you wait",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "While a save or a fetch runs, play a game that follows its progress.",
}
