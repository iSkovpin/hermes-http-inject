try:
    # Normal path: Hermes imports this directory as a package.
    from .adapter import register
except ImportError:  # pragma: no cover
    # Fallback when the module is imported flat / by path (pytest package
    # resolution, tooling) — the repo root is on sys.path via tests/conftest.py.
    from adapter import register

__all__ = ["register"]
