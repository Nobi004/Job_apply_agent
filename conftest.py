"""Root conftest — runs before any test collection."""
import os

# Set JWT_SECRET_KEY before any src.auth imports happen
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
