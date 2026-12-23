# all data access: the only file that touches the users dict
from datetime import datetime, timezone, timedelta
import threading
import secrets

############### USERS ######################

_users: dict[int, dict] = {}    #{id: {"id", "email", "password_hash", "created_at"}}      #leading underscore = "private to this file"
_user_id_by_email: dict[str, int] = {}   # email -> id: an "index" for fast, unique lookups
_user_id = 1
_users_lock = threading.Lock()  # to prevent multiple registrations of the same email ID concurrently 

def create_user(email: str, password_hash: str) -> dict | None:
    global _user_id
    email = email.strip().lower()
    with _users_lock:   #Without a lock, two simultaneous registrations for the same email ID could happen. . 
        if email in _user_id_by_email:
            return None
        user = {'id':_user_id, 'email': email, 'password_hash': password_hash, 'created_at': datetime.now(timezone.utc)}
        _users[_user_id]= user
        _user_id_by_email[email] = _user_id
        _user_id+= 1
    return user
    
def list_users(limit: int | None = None)-> list[dict]:
    users = list(_users.values())
    return users[:limit] if limit is not None else users

def get_user(user_id: int) -> dict | None:
    return _users.get(user_id)

def get_user_by_email(email: str)-> dict | None:
    user_id = _user_id_by_email.get(email.strip().lower())
    return _users[user_id] if user_id is not None else None

def delete_user(user_id: int)-> bool:
    with _users_lock:   
        user = _users.pop(user_id, None)
        if not user:
            return False
        del _user_id_by_email[user['email']]    # keep the index in sync
    return True

################# NOTES ####################

_notes: dict[int,dict] = {}     # note[] = {id,{id, title, body, created_at}}
_note_id = 1
_note_lock = threading.Lock()

def create_note (title: str, body: str) -> dict:
    global _note_id
    with _note_lock:
        note = {"id": _note_id, "title": title, "body": body, "created_at": datetime.now(timezone.utc)}
        _notes[_note_id] = note
        _note_id+=1
    return note

def list_notes(limit: int, offset: int)-> list[dict]:
    notes = [_notes[key] for key in range(offset, min(offset+limit, len(_notes)))]
    return notes

def get_note(note_id)-> dict | None:
    if note_id not in _notes:
        return None
    return _notes[note_id]

################# SESSION ###################

_sessions: dict[str, dict] = {}     #{sid: {"user_id", "expires_at"}}
def create_session(user_id: int, ttl_seconds: int = 3600) -> str:
    sid = secrets.token_urlsafe(32)     # 256 bits - impossible to guess
    _sessions[sid] = {'user_id': user_id, 'expires_at': datetime.now(timezone.utc) + timedelta(seconds= ttl_seconds)}
    return sid

def get_session(sid: str)-> dict | None:
    session = _sessions.get(sid, None)
    if not session:
        return None
    elif session['expires_at']< datetime.now(timezone.utc):
        _sessions.pop(sid, None)
        return None
    else: return session

def delete_session(sid: str) -> None:
    session = _sessions.pop(sid, None)

def delete_user_sessions(user_id: int) -> None:
    to_delete = [sid for sid, s in _sessions.items() if s["user_id"] == user_id]
    for session in to_delete:
        _sessions.pop(session, None)

############## REFRESH TOKENS #################

import hashlib

_refresh_tokens: dict[str, dict] = {}     # {sha256(token):{"user_id", "expires_at", "used"}}
_refresh_lock = threading.Lock()

def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

def create_refresh_token(user_id: int, days: int = 7) -> str:
    token = secrets.token_urlsafe(32)
    with _refresh_lock:
        _refresh_tokens[_hash(token)] = {'user_id': user_id, 'expires_at': datetime.now(timezone.utc) + timedelta(days= days), 'used': False}
    # store under _hash(token): user_id, expires_at, used=False
    return token                           # the raw token is returned ONCE and never stored

def use_refresh_token(token: str) -> int | None:
    """Returns the user_id if the token is valid and unused, and marks it used."""
    with _refresh_lock:
        user_token = _refresh_tokens.get(_hash(token))
        if user_token is None or (user_token['expires_at'] < datetime.now(timezone.utc)):
            return None
        user_id = user_token['user_id']
        if user_token['used'] == True:
            _revoke_locked(user_id)
            return None
        user_token['used'] = True
        return user_id
        # 1. look up _hash(token); missing or expired → None
        # 2. already used → REUSE DETECTED: revoke ALL of that user's refresh tokens → None
        # 3. otherwise mark used=True and return user_id

def _revoke_locked(user_id: int) -> None:
    for h in [h for h, info in _refresh_tokens.items() if info["user_id"] == user_id]:
        _refresh_tokens.pop(h, None)

def revoke_user_refresh_tokens(user_id: int) -> None:   # public: takes the lock
    with _refresh_lock:
        _revoke_locked(user_id)