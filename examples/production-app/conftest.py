# Empty on purpose: this file's presence at the project root (sibling to
# app/, not inside tests/) is what makes pytest add examples/production-app/
# to sys.path, so `from app import create_app` in tests/test_app.py resolves
# regardless of the directory pytest is invoked from.
