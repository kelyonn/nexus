"""Runtime configuration, read entirely from the environment (12-factor).

Kubernetes is what actually populates these: ``VERSION``/``LOG_LEVEL`` come
from ``app.env`` in nexus.yaml, ``API_TOKEN`` from ``app.secrets`` (a real
Kubernetes Secret via ``secretKeyRef`` — see ../nexus.yaml and
nexus_cli/core/secrets.py in the parent repo). Nothing here ever hardcodes a
credential; the app doesn't even have a "default token" to fall back to.
"""

from __future__ import annotations

import os


class Config:
    """A plain class, not class-level ``os.getenv(...)`` attributes:
    those are evaluated once at *import* time, which is fine for a real
    container (env vars are set before the process starts) but wrong for
    tests, which need a fresh read per ``create_app()`` call after
    ``monkeypatch.setenv(...)`` — see ``__init__`` below.
    """

    def __init__(self) -> None:
        #: Deployed app version — surfaced on `/version` and in every log
        #: line so a canary rollout is verifiable without guessing which
        #: pod answered.
        self.VERSION: str = os.getenv("VERSION", "dev")

        #: Standard Python logging level name.
        self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

        #: Shared-secret token gating the write endpoints (POST/PATCH/DELETE
        #: on /api/v1/tasks). Deliberately allowed to be unset: that's what
        #: running the app locally with `python wsgi.py` (no nexus.yaml, no
        #: cluster) looks like, and this app should still start and be
        #: usable in that mode rather than crash-looping on import.
        #: `create_app()` logs a single clear warning at startup when it's
        #: unset — see app/__init__.py — so "auth is open" is loud, not
        #: silent, the same "honest default, visible in writing" philosophy
        #: nexus_cli/core/config.py's SecurityConfig docstring uses for
        #: runAsNonRoot.
        self.API_TOKEN: str | None = os.getenv("API_TOKEN") or None

        #: gunicorn worker count — see gunicorn.conf.py. Exposed here too
        #: since `/healthz` reports it (useful when checking whether a pod
        #: actually picked up a resources.limits.cpu change).
        self.WEB_CONCURRENCY: str = os.getenv("WEB_CONCURRENCY", "2")
