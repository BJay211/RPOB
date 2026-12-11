from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.core.config import get_settings

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def issue_token(user_id: int) -> str:
    serializer = URLSafeTimedSerializer(
        get_settings().secret_key.get_secret_value(), salt="session"
    )
    return serializer.dumps({"uid": user_id, "issued": datetime.now(UTC).isoformat()})


def read_token(token: str) -> int | None:
    serializer = URLSafeTimedSerializer(
        get_settings().secret_key.get_secret_value(), salt="session"
    )
    try:
        return int(serializer.loads(token, max_age=int(timedelta(hours=8).total_seconds()))["uid"])
    except (BadSignature, KeyError, TypeError, ValueError):
        return None
