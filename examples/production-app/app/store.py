"""In-memory task store.

Deliberately not a database. This is still a demo app — the point of
`examples/production-app` is a realistic *shape* (structured logging, auth,
metrics, health checks, multi-stage/non-root Docker, gunicorn) that nexus
deploy/status/watch/rollback exercise meaningfully, not a real persistence
layer nexus itself has no opinion about. A real service would swap this
module for a Postgres/Redis client behind the same three functions and
nothing else in the app would change.

One real consequence worth knowing if you deploy this with replicas > 1
(the shipped nexus.yaml uses 3): gunicorn workers are separate processes,
and each pod is a separate container, so this store is per-process — a task
created via one pod/worker won't be visible on another. `nexus status`
showing "3/3 ready" is honest; `curl`-ing the Service in a loop and seeing a
task appear/disappear as you land on different pods is *this* module's
limitation, not a bug in nexus. Exactly the kind of thing a real backing
store (or sticky sessions, or neither — just don't keep state in the pod)
fixes.
"""

from __future__ import annotations

import itertools
import threading
import time
from typing import Any

_lock = threading.Lock()
_tasks: dict[int, dict[str, Any]] = {}
_id_counter = itertools.count(1)


def reset() -> None:
    """Test-only: clear all state between test cases."""
    with _lock:
        _tasks.clear()


def list_tasks() -> list[dict[str, Any]]:
    with _lock:
        return sorted(_tasks.values(), key=lambda t: t["id"])


def create_task(title: str) -> dict[str, Any]:
    with _lock:
        task_id = next(_id_counter)
        task = {
            "id": task_id,
            "title": title,
            "done": False,
            "created_at": time.time(),
        }
        _tasks[task_id] = task
        return dict(task)


def get_task(task_id: int) -> dict[str, Any] | None:
    with _lock:
        task = _tasks.get(task_id)
        return dict(task) if task else None


def update_task(task_id: int, **fields: Any) -> dict[str, Any] | None:
    with _lock:
        task = _tasks.get(task_id)
        if task is None:
            return None
        task.update(fields)
        return dict(task)


def delete_task(task_id: int) -> bool:
    with _lock:
        return _tasks.pop(task_id, None) is not None


def stats() -> dict[str, int]:
    with _lock:
        done = sum(1 for t in _tasks.values() if t["done"])
        return {"total": len(_tasks), "done": done, "pending": len(_tasks) - done}
