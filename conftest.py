"""The extensions' tests use BooruLab's own test helpers (``tests/fixtures.py``,
``tests/fake_api.py``): from a BooruLab source tree named by ``BOORULAB_SRC``, the folder
above this one (BooruLab's own repository, which holds these extensions while they are
developed), or a ``boorulab`` folder beside this one."""

from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _boorulab_source() -> Path | None:
    named = os.environ.get("BOORULAB_SRC")
    for candidate in ([Path(named)] if named else []) + [HERE.parent, HERE.parent / "boorulab"]:
        if (candidate / "tests" / "fixtures.py").is_file():
            return candidate.resolve()
    return None


_SOURCE = _boorulab_source()
if _SOURCE is None:
    raise RuntimeError(
        "the extensions' tests need BooruLab's source tree for its test helpers: set "
        "BOORULAB_SRC to a checkout of https://github.com/bi-toru-to/boorulab"
    )
if str(_SOURCE) not in sys.path:
    sys.path.insert(0, str(_SOURCE))
