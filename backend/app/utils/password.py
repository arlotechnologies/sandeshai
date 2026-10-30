"""Password Hashing and Verification Utilities."""

import hashlib
import os
import hmac

try:
    from passlib.context import CryptContext
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    HAS_PASSLIB = True
except Exception:
    HAS_PASSLIB = False


def hash_password(password: str) -> str:
    """Hash a plaintext password securely."""
    if not password:
        raise ValueError("Password cannot be empty")

    if HAS_PASSLIB:
        try:
            return pwd_context.hash(password)
        except Exception:
            pass

    # High-security standard library fallback (PBKDF2-HMAC-SHA256 with 100,000 iterations)
    salt = os.urandom(16).hex()
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000)
    return f"pbkdf2_sha256${salt}${key.hex()}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its stored hash."""
    if not plain_password or not hashed_password:
        return False

    if HAS_PASSLIB and not hashed_password.startswith("pbkdf2_sha256$"):
        try:
            return pwd_context.verify(plain_password, hashed_password)
        except Exception:
            pass

    if hashed_password.startswith("pbkdf2_sha256$"):
        parts = hashed_password.split("$")
        if len(parts) == 3:
            salt = parts[1]
            stored_key = parts[2]
            key = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 100000)
            return hmac.compare_digest(key.hex(), stored_key)

    # Legacy placeholder check (backward compatibility during migration)
    if hashed_password.startswith("hashed_placeholder_"):
        return plain_password == hashed_password.replace("hashed_placeholder_", "")

    return False
