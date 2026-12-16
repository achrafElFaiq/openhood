import os

DSN = os.environ.get("DATABASE_URL", "postgresql://depot:test@db.test:5432/depot")
