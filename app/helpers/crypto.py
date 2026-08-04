from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings
from app.models import GithubConnection


def _fernet() -> Fernet:
    return Fernet(settings.encryption_key.encode())


def encrypt_token(plaintext: str) -> bytes:
    return _fernet().encrypt(plaintext.encode())


def decrypt_token(token: bytes) -> str:
    return _fernet().decrypt(token).decode()


def get_github_access_token(connection: GithubConnection) -> str:
    if connection.access_token_encrypted:
        return decrypt_token(connection.access_token_encrypted)
    return connection.access_token
