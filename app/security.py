from pwdlib import PasswordHash
from app import store

_ph = PasswordHash.recommended()

def hash_password(password: str) -> str:
    return _ph.hash(password)

def verify_password(password: str, password_hash: str) -> bool:
    return _ph.verify(password, password_hash)

def authenticate_user(email: str, password: str) -> dict | None :
    user = (store.get_user_by_email(email))
    if user:
        password_hash = user['password_hash']
        if verify_password(password, password_hash):
            return user
    return None

import jwt
from datetime import datetime, timedelta, timezone
from app.config import JWT_SECRET

ALGORITHM = "HS256"

def create_access_token(user_id: int, minutes: int = 10) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=minutes)}
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)

def decode_access_token(token: str) -> int | None:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
        return int(payload['sub'])
    except (jwt.InvalidTokenError, ValueError):
        return None
