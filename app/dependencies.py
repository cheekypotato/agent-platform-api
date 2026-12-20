from typing import Annotated
from fastapi import Cookie, HTTPException
from app import store

def get_current_user(sid: Annotated[str | None, Cookie()] = None) -> dict | None:
    session = store.get_session(sid)
    if not session:
        raise HTTPException(status_code=401, detail= 'invalid session')
    user = store.get_user(session["user_id"])
    if user is None:
        raise HTTPException(status_code=401, detail="invalid session")
    return user

def pagination(limit: int = 20, offset:int = 1):
    return {'limit': min(limit,100), 'offset': offset}

def get_note_or_404(note_id: int):
    note = store.get_note(note_id)
    if not note:
        raise HTTPException(status_code=404)
    return note
