#!/bin/sh
# Railway start script: $PORT is expanded by the shell at runtime
exec gunicorn --bind "0.0.0.0:${PORT:-8000}" --workers 1 --threads 8 --timeout 120 wsgi:app