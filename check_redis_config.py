
import os
from pathlib import Path
from core.config import get_settings

settings = get_settings()

print("\n========== REDIS CONFIGURATION CHECK ==========")

print("Working directory:", Path.cwd())
print(".env exists:", Path(".env").exists())

print("\nCore Settings:")
print("Redis host:", settings.redis_host)
print("Redis port:", settings.redis_port)
print("Redis SSL:", settings.redis_ssl)
print("Redis password configured:", bool(settings.redis_password))

print("\nAPI Environment:")
print("REDIS_HOST:", os.getenv("REDIS_HOST"))
print("REDIS_PORT:", os.getenv("REDIS_PORT"))
print("REDIS_SSL:", os.getenv("REDIS_SSL"))

print("\n===============================================")
