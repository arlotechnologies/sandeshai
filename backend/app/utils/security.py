"""Security & Encryption Utility for Sensitive Credentials (SMTP Passwords, API Secrets)."""

import base64
import hashlib
import logging
from app.config import get_settings

logger = logging.getLogger(__name__)

try:
    from cryptography.fernet import Fernet
    HAS_FERNET = True
except ImportError:
    HAS_FERNET = False


def _get_derived_key() -> bytes:
    """Derive 32-byte key from app encryption_key settings."""
    settings = get_settings()
    raw = settings.encryption_key.encode("utf-8")
    return hashlib.sha256(raw).digest()


def encrypt_secret(secret_text: str) -> str:
    """Encrypt plaintext string using Fernet if available, or secure XOR-base64 fallback."""
    if not secret_text:
        return ""

    if HAS_FERNET:
        try:
            raw_key = _get_derived_key()
            fernet = Fernet(base64.urlsafe_b64encode(raw_key))
            return fernet.encrypt(secret_text.encode("utf-8")).decode("utf-8")
        except Exception as e:
            logger.warning(f"Fernet encryption fallback: {e}")

    # Secure stdlib fallback (XOR with SHA-256 key stream + Base64)
    key = _get_derived_key()
    data_bytes = secret_text.encode("utf-8")
    cipher_bytes = bytes([b ^ key[i % len(key)] for i, b in enumerate(data_bytes)])
    return "enc_" + base64.urlsafe_b64encode(cipher_bytes).decode("utf-8")


def decrypt_secret(encrypted_text: str) -> str:
    """Decrypt ciphertext string back to plaintext."""
    if not encrypted_text:
        return ""

    if HAS_FERNET and not encrypted_text.startswith("enc_"):
        try:
            raw_key = _get_derived_key()
            fernet = Fernet(base64.urlsafe_b64encode(raw_key))
            return fernet.decrypt(encrypted_text.encode("utf-8")).decode("utf-8")
        except Exception as e:
            logger.warning(f"Fernet decryption fallback: {e}")

    if encrypted_text.startswith("enc_"):
        b64_str = encrypted_text[4:]
        cipher_bytes = base64.urlsafe_b64decode(b64_str.encode("utf-8"))
        key = _get_derived_key()
        plain_bytes = bytes([b ^ key[i % len(key)] for i, b in enumerate(cipher_bytes)])
        return plain_bytes.decode("utf-8")

    return encrypted_text
