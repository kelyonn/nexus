"""`/api/v1` — a small task-list REST API.

Real enough to be worth deploying (CRUD, validation, auth, per-route
metrics) without pulling in an ORM or a database for what is still a demo
app — see store.py's docstring for that tradeoff.
"""

from __future__ import annotations

import functools
import logging

from flask import Blueprint, current_app, jsonify, request

from app import store
from app.metrics import tasks_created_total, tasks_deleted_total

bp = Blueprint("api", __name__, url_prefix="/api/v1")
log = logging.getLogger("app.api")

_MAX_TITLE_LEN = 200


def require_api_token(fn):
    """Gate write endpoints behind `X-API-Token` when API_TOKEN is
    configured (see Config.API_TOKEN's docstring for the unset-token case).
    """

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        expected = current_app.config["API_TOKEN"]
        if expected is None:
            return fn(*args, **kwargs)
        got = request.headers.get("X-API-Token", "")
        if got != expected:
            return jsonify({"error": "missing or invalid X-API-Token header"}), 401
        return fn(*args, **kwargs)

    return wrapper


@bp.get("/tasks")
def list_tasks():
    return jsonify({"tasks": store.list_tasks()}), 200


@bp.post("/tasks")
@require_api_token
def create_task():
    body = request.get_json(silent=True) or {}
    title = body.get("title")
    if not isinstance(title, str) or not title.strip():
        return jsonify({"error": "'title' is required and must be a non-empty string"}), 400
    if len(title) > _MAX_TITLE_LEN:
        return jsonify({"error": f"'title' must be at most {_MAX_TITLE_LEN} characters"}), 400
    task = store.create_task(title.strip())
    tasks_created_total.inc()
    log.info("task created id=%s", task["id"])
    return jsonify(task), 201


@bp.get("/tasks/<int:task_id>")
def get_task(task_id: int):
    task = store.get_task(task_id)
    if task is None:
        return jsonify({"error": f"no task with id {task_id}"}), 404
    return jsonify(task), 200


@bp.patch("/tasks/<int:task_id>")
@require_api_token
def update_task(task_id: int):
    body = request.get_json(silent=True) or {}
    fields = {}
    if "title" in body:
        title = body["title"]
        if not isinstance(title, str) or not title.strip():
            return jsonify({"error": "'title' must be a non-empty string"}), 400
        fields["title"] = title.strip()
    if "done" in body:
        if not isinstance(body["done"], bool):
            return jsonify({"error": "'done' must be a boolean"}), 400
        fields["done"] = body["done"]
    if not fields:
        return jsonify({"error": "nothing to update — send 'title' and/or 'done'"}), 400
    task = store.update_task(task_id, **fields)
    if task is None:
        return jsonify({"error": f"no task with id {task_id}"}), 404
    return jsonify(task), 200


@bp.delete("/tasks/<int:task_id>")
@require_api_token
def delete_task(task_id: int):
    if not store.delete_task(task_id):
        return jsonify({"error": f"no task with id {task_id}"}), 404
    tasks_deleted_total.inc()
    return "", 204


@bp.get("/tasks/stats")
def task_stats():
    return jsonify(store.stats()), 200


@bp.get("/boom")
def boom():
    # Deliberate 500, same purpose as flask-demo's /boom: gives the
    # dashboard's HTTP error-rate panel (PRD §10.4) something to show. Not a
    # real feature — a production API wouldn't ship this.
    log.error("deliberate failure for the error-rate panel")
    return jsonify({"error": "deliberate failure for the error-rate panel"}), 500
