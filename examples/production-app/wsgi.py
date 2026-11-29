"""gunicorn entrypoint: `gunicorn wsgi:application` (see Dockerfile CMD and
gunicorn.conf.py). Also runnable directly (`python wsgi.py`) for local
development without gunicorn — mirrors examples/flask-demo's `app.run(...)`
entrypoint so this app is just as easy to run outside a container.
"""

from __future__ import annotations

from app import create_app

application = create_app()

if __name__ == "__main__":
    application.run(host="0.0.0.0", port=5050, debug=False)
