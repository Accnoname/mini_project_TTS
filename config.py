import os
from dotenv import load_dotenv

load_dotenv()
# Separate local database: the week-1 auth.db is never modified automatically.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./week3.db")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:16389/0")
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27028")
MONGO_DATABASE = os.getenv("MONGO_DATABASE", "supermarket")
CACHE_TTL = 30
