"""App factory.

A factory (not a module-level `app = Flask(__name__)`) so tests can build
independent instances with independent config (see tests/test_app.py) and so
gunicorn's multiple worker *processes* each get their own clean
initialization rather than forking mid-setup.
"""

from __future__ import annotations

import logging
import time
import uuid

from flask import Flask, g, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics

from app.config import Config
from app.logging_utils import configure_logging

log = logging.getLogger("app")


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config())

    configure_logging(app.config["LOG_LEVEL"])

    if app.config["API_TOKEN"] is None:
        log.warning(
            "API_TOKEN is not set — /api/v1/tasks write endpoints are running "
            "WITHOUT authentication. Set app.secrets in nexus.yaml (see "
            "../nexus.yaml) to fix this in a real deployment."
        )

    # --- request-scoped correlation id + structured access log ---
    @app.before_request
    def _start_timer():
        g.request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        g._start = time.time()

    @app.after_request
    def _log_and_tag(response):
        response.headers["X-Request-ID"] = getattr(g, "request_id", "-")
        duration_ms = round((time.time() - getattr(g, "_start", time.time())) * 1000, 2)
        log.info(
            "%s %s -> %s (%.2fms)",
            request.method,
            request.path,
            response.status_code,
            duration_ms,
        )
        return response

    # --- JSON error handlers (a bare Flask app returns HTML 404/500 pages,
    # wrong content-type for an API) ---
    @app.errorhandler(404)
    def _not_found(_exc):
        return jsonify({"error": "not found"}), 404

    @app.errorhandler(500)
    def _internal_error(exc):
        log.exception("unhandled exception", exc_info=exc)
        return jsonify({"error": "internal server error"}), 500

    # --- metrics: automatic HTTP metrics (request count/latency/in-progress
    # by method/path/status) exposed at nexus.yaml's app.metricsPath ---
    PrometheusMetrics(app, path=app.config.get("METRICS_PATH", "/metrics"))

    # --- routes ---
    from app.api import bp as api_bp
    from app.health import bp as health_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(api_bp)

    @app.get("/")
    def index():
        return jsonify(
            {
                "service": "taskflow-api",
                "version": app.config["VERSION"],
                "endpoints": [
                    "/healthz",
                    "/version",
                    "/metrics",
                    "/api/v1/tasks",
                    "/api/v1/tasks/<id>",
                    "/api/v1/tasks/stats",
                ],
            }
        ), 200

    return app
