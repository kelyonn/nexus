"""gunicorn config (auto-loaded from cwd by `gunicorn wsgi:application`, see
Dockerfile's CMD). Kept as a real config file rather than CLI flags so it's
one reviewable place for the production knobs, matching how nexus.yaml keeps
this app's k8s knobs in one file too.
"""

from __future__ import annotations

import os

bind = "0.0.0.0:5050"

# nexus.yaml's app.resources.limits.cpu is 250m (a quarter of one core) —
# more sync workers than that can usefully schedule just adds idle memory,
# so this defaults to 2 and is still overridable via WEB_CONCURRENCY (the
# same env var name Heroku's gunicorn buildpack popularized) without
# touching this file or rebuilding the image.
workers = int(os.getenv("WEB_CONCURRENCY", "2"))
worker_class = "sync"

# Kubernetes sends SIGTERM and then waits `terminationGracePeriodSeconds`
# (30s, the k8s default — nexus's schema doesn't currently expose overriding
# it) before SIGKILL. graceful_timeout gives in-flight requests up to 25s to
# finish before gunicorn itself gives up on a worker, staying safely under
# that 30s budget.
graceful_timeout = 25
timeout = 30

# Log to stdout/stderr as plain gunicorn lines (access log separate from the
# app's own JSON lines in app/logging_utils.py — both land on stdout, which
# is all `kubectl logs` / `nexus logs` need).
accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info").lower()

# PYTHONDONTWRITEBYTECODE (set in the Dockerfile) plus never writing a pid
# file here means this process makes zero filesystem writes in steady state
# — see nexus.yaml's app.security comment for why that matters even though
# readOnlyRootFilesystem isn't turned on.
