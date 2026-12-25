import hashlib
import uuid
from datetime import datetime, timedelta, timezone
import bcrypt
from jose import JWTError, jwt
from app.core.config import settings
from app.core.redis import get_redis


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_access_token(user_id: uuid.UUID) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(user_id), "type": "access", "exp": exp}, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: uuid.UUID) -> tuple[str, str]:
    jti = str(uuid.uuid4())
    exp = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    token = jwt.encode({"sub": str(user_id), "type": "refresh", "jti": jti, "exp": exp}, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return token, jti


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except JWTError as exc:
        raise ValueError("Invalid token") from exc


def store_refresh_token(user_id: uuid.UUID, jti: str, token: str) -> None:
    r = get_redis()
    ttl = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
    r.setex(f"refresh:{user_id}:{jti}", ttl, hash_token(token))


def verify_refresh_token(user_id: uuid.UUID, jti: str, token: str) -> bool:
    r = get_redis()
    stored = r.get(f"refresh:{user_id}:{jti}")
    return stored is not None and stored == hash_token(token)


def revoke_refresh_token(user_id: uuid.UUID, jti: str) -> None:
    get_redis().delete(f"refresh:{user_id}:{jti}")
