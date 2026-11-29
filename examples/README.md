# examples — sample apps for demos and e2e tests

**`flask-demo/`** — promoted from `legacy/app/` (the original demo's Flask
color app: env-driven `VERSION`/`BG_COLOR`, `/healthz` health endpoint, port
5050). Ships with a working `nexus.yaml` and is used as:

- the golden-test fixture (`tests/unit/test_render.py` — rendered templates
  reproduce the archived legacy manifests)
- the app used for live Minikube verification of every command

Each example = app source + `Dockerfile` + `nexus.yaml`, so a new user can run
the PRD's 10-minute quickstart (`nexus init` → `nexus deploy`) against
something real.

**`production-app/`** — a second, larger example (`taskflow-api`): a
gunicorn-served Flask task-list API with CRUD + auth, structured JSON
logging, custom Prometheus metrics, health checks that touch real app
state, and a non-root multi-stage Docker image. Exists to exercise more of
`nexus.yaml`'s schema at once (`app.secrets`, tuned `app.resources`,
`app.security` hardening, `replicas: 3` so `topologySpreadConstraints` +
the `PodDisruptionBudget` actually render) — see its own `README.md`.
Deliberately kept separate from `flask-demo/` rather than expanding it in
place, since `flask-demo/` is the render golden-test fixture and the app
used for CI's e2e suite; changing it would move both.
