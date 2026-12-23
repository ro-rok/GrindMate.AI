"""Fernet encryption for the model keys learners store."""
import logging

from cryptography.fernet import Fernet, InvalidToken

from ..config import get_settings

logger = logging.getLogger("grindmate")
_fernet: Fernet | None = None


def _get() -> Fernet:
    global _fernet
    if _fernet is None:
        key = get_settings().encryption_key
        if key:
            _fernet = Fernet(key.encode())
        elif get_settings().is_production:
            raise RuntimeError("ENCRYPTION_KEY is not set")
        else:
            logger.warning("No ENCRYPTION_KEY: using a temporary key, saved model keys will not survive a restart")
            _fernet = Fernet(Fernet.generate_key())
    return _fernet


def encrypt(plaintext: str) -> str:
    return _get().encrypt(plaintext.encode()).decode()


def decrypt(token: str) -> str | None:
    try:
        return _get().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        logger.warning("A stored model key could not be decrypted")
        return None
