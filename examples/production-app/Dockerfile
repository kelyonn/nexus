# Multi-stage build: the `builder` stage has pip/wheel/gcc-adjacent build
# tooling on it, the final stage doesn't — smaller image, smaller attack
# surface, no compiler sitting in a container that's reachable from the
# internet if this were ever pushed to a real registry.
FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim
WORKDIR /app

# PYTHONDONTWRITEBYTECODE: no .pyc writes anywhere in the image (including
# app/__pycache__) — this container makes zero filesystem writes in steady
# state, see gunicorn.conf.py's closing comment. PYTHONUNBUFFERED: stdout
# isn't line-buffered, so `kubectl logs -f` / `nexus logs` show output as
# it happens instead of only on buffer flush.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY --from=builder /install /usr/local
COPY app/ ./app/
COPY wsgi.py gunicorn.conf.py ./

# Matches examples/flask-demo/Dockerfile's convention (USER 10001) and
# nexus.yaml's app.security.runAsUser: 10001 below — same uid in the image
# and in the Pod spec, so `securityContext.runAsNonRoot: true` isn't fighting
# an image that only *sort of* supports it.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser
USER 10001

EXPOSE 5050

CMD ["gunicorn", "wsgi:application"]
