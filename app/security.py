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