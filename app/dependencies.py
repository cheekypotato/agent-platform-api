from typing import Annotated
from fastapi import Cookie, HTTPException, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from app import store
from app.security import decode_access_token

# def get_current_user(sid: Annotated[str | None, Cookie()] = None) -> dict | None:
#     session = store.get_session(sid)
#     if not session:
#         raise HTTPException(status_code=401, detail= 'invalid session')
#     user = store.get_user(session["user_id"])
#     if user is None:
#         raise HTTPException(status_code=401, detail="invalid session")
#     return user

def pagination(limit: int = 20, offset:int = 1):
    return {'limit': min(limit,100), 'offset': offset}

def get_note_or_404(note_id: int):
    note = store.get_note(note_id)
    if not note:
        raise HTTPException(status_code=404)
    return note

bearer = HTTPBearer(auto_error=False)      # reads "Authorization: Bearer <token>"; None if absent
# get_current_user now accepts 2 ways of authentication : sessionID or JWT token
def get_current_user(
    sid: Annotated[str | None, Cookie()] = None,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)] = None,
) -> dict:
    # Token based authentication
    if creds:
        user_id = decode_access_token(creds.credentials)
        if  user_id is None:
            raise HTTPException(status_code=401, detail="invalid token" )
        user = store.get_user(user_id)
        if user is None:
            raise HTTPException(status_code=401, detail= "invalid user")
        return user
    # Session based authentication (same as earlier)
    if sid:
        session = store.get_session(sid)
        if session is None:
            raise HTTPException(status_code=401, detail= 'invalid session')
        user = store.get_user(session["user_id"])
        if user is None:
            raise HTTPException(status_code=401, detail="invalid session")
        return user
    # if no authentication then raise
    raise HTTPException(status_code=401, detail="not authenticated")