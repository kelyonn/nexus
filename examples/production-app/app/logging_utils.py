"""Structured (JSON-lines) logging to stdout.

No dependency on python-json-logger or similar — this app stays on Flask +
gunicorn + prometheus-flask-exporter (matching examples/flask-demo's minimal
dependency footprint), so a ~20-line formatter is cheaper than a new
dependency for three fields. Every line is one JSON object: a log
aggregator (Loki, CloudWatch, whatever) can parse it without a grok pattern,
and `request_id` ties a request's access log line to whatever the app itself
logged while handling it.
"""

from __future__ import annotations

import json
import logging
import sys
import time

from flask import g, has_request_context


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if has_request_context():
            payload["request_id"] = getattr(g, "request_id", None)
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def configure_logging(level: str) -> None:
    """Replace Flask/gunicorn's default handlers with one JSON-to-stdout
    handler. Idempotent — safe to call once per worker process, which is
    what create_app() does (gunicorn forks a fresh process per worker, each
    running create_app() itself)."""
    root = logging.getLogger()
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    root.setLevel(level)
