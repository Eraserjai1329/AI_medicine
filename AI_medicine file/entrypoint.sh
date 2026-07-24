#!/bin/sh
set -e

# Wait for the database server to accept connections (extra safety net
# on top of docker-compose's healthcheck-based `depends_on`).
python - <<'PY'
import os
import sys
import time

import db

for attempt in range(30):
    try:
        conn = db.get_connection()
        conn.close()
        print("Database is reachable.")
        break
    except Exception as e:
        print(f"Waiting for database... ({attempt + 1}/30) [{e}]")
        time.sleep(2)
else:
    print("Database never became reachable.", file=sys.stderr)
    sys.exit(1)
PY

python init_db.py
exec gunicorn --bind 0.0.0.0:5000 --workers 2 app:app
