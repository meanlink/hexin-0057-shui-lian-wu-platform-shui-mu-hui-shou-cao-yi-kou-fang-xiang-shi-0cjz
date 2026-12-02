import os

os.environ.setdefault("DATABASE_URL", "postgresql://unused:unused@localhost/unused")
os.environ.setdefault("REDIS_URL", "redis://localhost/0")
os.environ.setdefault("PROJECT_ID", "test-suite")
os.environ.setdefault("JWT_SECRET", "test-secret-key-with-32-characters!!")
