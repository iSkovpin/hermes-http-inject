"""Pytest bootstrap for the http-inject plugin tests.

The plugin lives at the repo root (``adapter.py`` + ``__init__.py``) and the
directory name contains a hyphen, so it is not importable as a package under its
own name. This conftest puts the repo root on ``sys.path`` and loads
``adapter.py`` once as an importable module ``http_inject_adapter`` so tests can
simply ``import http_inject_adapter``.

Requires a Hermes install on the path (``adapter.py`` imports ``gateway.*``):
see ``docs/INSTALL.md`` (dev section) for the isolated-venv recipe.
"""

import importlib.util
import pathlib
import sys

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

_spec = importlib.util.spec_from_file_location(
    "http_inject_adapter", _REPO_ROOT / "adapter.py"
)
http_inject_adapter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(http_inject_adapter)
sys.modules.setdefault("http_inject_adapter", http_inject_adapter)
