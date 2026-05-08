#!/bin/bash
set -e

echo "Waiting for PostgreSQL..."
python << 'EOF'
import sys
import time
import psycopg2
import os

retries = 30
while retries > 0:
    try:
        conn = psycopg2.connect(os.environ['DATABASE_URL'])
        conn.close()
        print("PostgreSQL is ready.")
        sys.exit(0)
    except psycopg2.OperationalError:
        retries -= 1
        print(f"PostgreSQL unavailable, retrying... ({retries} retries left)")
        time.sleep(1)

print("Could not connect to PostgreSQL after 30 retries. Exiting.")
sys.exit(1)
EOF

echo "Running migrations..."
python manage.py migrate --no-input

echo "Starting Gunicorn..."
exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers ${GUNICORN_WORKERS:-4} \
    --timeout 120 \
    --access-logfile - \
    --error-logfile -
