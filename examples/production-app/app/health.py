"""Health/version endpoints.

nexus.yaml's `app.healthPath` (see ../nexus.yaml) points at `/healthz`, and
deployment.yaml.j2 wires that single path into all three probes
(startupProbe/readinessProbe/livenessProbe — nexus's schema has one health
path, not three). `/healthz` is written to be a fair check for all three: it
touches the task store under its lock (proves the process isn't deadlocked)
and does no I/O beyond that (nothing here can be "briefly slow" the way a
downstream-dependency check would be, which matters since the same path
backs the liveness probe — a flaky liveness check causes restarts, not just
failed readiness).
"""

from __future__ import annotations

import time

from flask import Blueprint, current_app, jsonify

from app import store

bp = Blueprint("health", __name__)

_started_at = time.time()


@bp.get("/healthz")
def healthz():
    # Touches the store (acquires its lock) rather than just returning 200
    # unconditionally — a real liveness signal, not a constant.
    counts = store.stats()
    return jsonify(
        {
            "status": "healthy",
            "version": current_app.config["VERSION"],
            "uptime_seconds": round(time.time() - _started_at, 1),
            "tasks": counts["total"],
        }
    ), 200


@bp.get("/version")
def version():
    return jsonify({"version": current_app.config["VERSION"]}), 200
