#!/bin/sh
# Container start: wait for the database, create the tables, optionally load demo data, start the server.
set -e
cd /app/src

python - <<'PY'
import sys, time
sys.path.insert(0, ".")
from sqlalchemy import create_engine, text
from app.config import Config

for attempt in range(30):
    try:
        with create_engine(Config.SQLALCHEMY_DATABASE_URI).connect() as conn:
            conn.execute(text("SELECT 1"))
        print("Database is reachable.")
        break
    except Exception as exc:
        print(f"Waiting for the database ({exc.__class__.__name__})...")
        time.sleep(2)
else:
    sys.exit("The database could not be reached.")
PY

flask --app app init-db
if [ "$SEED_DEMO_DATA" = "1" ]; then
    flask --app app seed
fi

# One worker on purpose: the auto-submit scheduler must run as a single instance (Design 3.1).
exec gunicorn --bind 0.0.0.0:5000 --workers 1 --threads 4 "app:create_app()"
