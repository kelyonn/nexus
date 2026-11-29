# taskflow-api — a bigger, more production-shaped Nexus example

`examples/flask-demo/` is deliberately tiny (one route, no auth, no
persistence-adjacent state) — it exists to be the render golden-test
fixture (`tests/unit/test_render.py`) and the app used for live Minikube
verification of every `nexus` command, and both of those want it to stay
small and stable. This directory is a second, separate example: a small
but real-shaped service, built to exercise more of `nexus.yaml`'s schema at
once and to be worth actually deploying.

## What it is

A Flask task-list API (`taskflow-api`) served by gunicorn, with:

- **`/api/v1/tasks`** — CRUD (`GET`/`POST`/`PATCH`/`DELETE`), input
  validation, and `X-API-Token` auth on writes (`app/api.py`) — the token
  comes from `nexus.yaml`'s `app.secrets`, never from a hardcoded value.
- **`/healthz`, `/version`** — a liveness/readiness check that actually
  touches app state, not a hardcoded 200 (`app/health.py`).
- **`/metrics`** — automatic HTTP metrics (prometheus-flask-exporter) plus
  two custom counters (`taskflow_tasks_created_total`/`_deleted_total`,
  `app/metrics.py`).
- **Structured JSON logs** to stdout with a per-request correlation id
  (`app/logging_utils.py`, `app/__init__.py`).
- **A non-root, multi-stage, zero-filesystem-write Docker image**
  (`Dockerfile`, `gunicorn.conf.py`) — see `nexus.yaml`'s `app.security`
  comment for exactly where "zero writes" stops short of
  `readOnlyRootFilesystem: true` and why.
- **An in-memory store** (`app/store.py`) — the one deliberately-not-real
  part; see that file's docstring for what that means once you deploy with
  `replicas: 3`.

## Run it locally (no Docker, no cluster)

```bash
cd examples/production-app
python3 -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
pytest -q                 # 12 tests
python wsgi.py             # http://localhost:5050
```

## Run it in Docker

```bash
cd examples/production-app
docker build -t taskflow-api:v1 .
docker run --rm -p 5050:5050 -e VERSION=v1 -e API_TOKEN=dev-secret taskflow-api:v1
curl localhost:5050/healthz
curl -X POST localhost:5050/api/v1/tasks -H 'X-API-Token: dev-secret' -H 'Content-Type: application/json' -d '{"title":"ship it"}'
```

## Deploy it with Nexus

`nexus.yaml` in this directory pins `image: taskflow-api:v1` with
`imagePullPolicy: IfNotPresent` — built locally and loaded into the
cluster's image cache, not pulled from a registry:

```bash
# 1. Build the image
cd examples/production-app
docker build -t taskflow-api:v1 .

# 2. Get it into your cluster's image cache
minikube image load taskflow-api:v1          # Minikube
# kind load docker-image taskflow-api:v1     # Kind, if that's what you're using instead

# 3. Set the secret nexus.yaml's app.secrets names (never put the real
#    value in nexus.yaml itself — see core/secrets.py in the parent repo)
export TASKFLOW_API_TOKEN=dev-secret

# 4. Deploy from a scratch directory, same pattern as the parent repo's
#    own manual-testing recipe (CLAUDE.md) — keeps nexus's git-sync step
#    (which does `git add k8s/ && git commit && git push`) away from any
#    repo you actually care about.
mkdir -p /tmp/taskflow-deploy && cd /tmp/taskflow-deploy
git init -b main
cp <path-to-nexus-repo>/examples/production-app/nexus.yaml .
source <path-to-nexus-repo>/venv/bin/activate
nexus deploy
nexus status
kubectl -n taskflow-api port-forward svc/taskflow-api 5050:80
```

No `git remote` is configured in the scratch directory, so `nexus deploy`'s
git-sync step will warn and soft-skip (by design — see `deploy.py`'s module
docstring) rather than fail the deploy or push anywhere. ArgoCD will show
`Sync: Unknown` for the same reason; the app itself is still fully up via
the direct `kubectl apply` path.

## What's worth trying once it's up

- `nexus status` — 3/3 ready, PodDisruptionBudget present (only renders at
  `replicas >= 2`).
- `kubectl get pods -n taskflow-api -o wide` — three pods spread across
  nodes if your cluster has more than one (topologySpreadConstraints).
- Hit `/api/v1/tasks` (via port-forward) in a loop right after creating a
  task — you'll sometimes get an empty list. That's `store.py`'s documented
  per-process in-memory limitation surfacing for real, not a bug.
- `platform.chaos: true` + `nexus chaos run` — kills a pod and lets you
  watch the PodDisruptionBudget keep the service available.
