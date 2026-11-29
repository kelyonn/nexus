"""Custom Prometheus counters, on top of prometheus-flask-exporter's
automatic HTTP request/latency/error metrics (request rate, error rate,
latency — PRD §10.4's dashboard panels, same library and metric-name
family as examples/flask-demo's app.py).

These two are app-specific business metrics, the kind a generic HTTP
exporter can't produce for you: how many tasks got created/deleted, not just
how many requests hit the endpoint that does it. Defined once at import time
(module-level, not per-request) since prometheus_client counters are meant
to be long-lived singletons.
"""

from __future__ import annotations

from prometheus_client import Counter

tasks_created_total = Counter("taskflow_tasks_created_total", "Total tasks created")
tasks_deleted_total = Counter("taskflow_tasks_deleted_total", "Total tasks deleted")
