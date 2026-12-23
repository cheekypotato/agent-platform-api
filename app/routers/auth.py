from fastapi import APIRouter, HTTPException, Cookie, Response, Depends
from app.schemas import UserCreate, UserOut, Login, RefreshIn
from app import security, store
from typing import Annotated
from app.dependencies import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", status_code=201)
def register(data: UserCreate) -> UserOut:
    password_hash = security.hash_password(password= data.password)
    user = store.create_user(data.email, password_hash)
    if not user:
        raise HTTPException(status_code=409, detail='email already registered')
    return user

@router.post("/theme")
def set_theme(response: Response):
    response.set_cookie("theme", "dark", httponly=True, samesite='lax', max_age= 3600)
    return {'ok': True}

@router.get("/theme")
def read_theme(theme: Annotated[str | None, Cookie()] = None):
    return {"theme": theme}

@router.post("/login")
def login(data: Login, response: Response):
    user = security.authenticate_user(data.email, data.password)
    if not user:
        raise HTTPException(status_code=401, detail="invalid email or password")
    sid = store.create_session(user['id'])
    response.set_cookie("sid", sid, httponly=True, samesite='lax', max_age=3600)
    return {'ok': True}

@router.post("/logout", status_code= 204)
def logout(response: Response, sid: Annotated[str | None, Cookie()] = None):
    store.delete_session(sid)
    response.delete_cookie("sid")

@router.post("/logout-all", status_code= 204)
def logout_all(user: Annotated[dict, Depends(get_current_user)], response: Response):
    store.delete_user_sessions(user["id"])
    response.delete_cookie("sid")
    store.revoke_user_refresh_tokens(user["id"])

@router.post("/token")
def token(data: Login):
    user = security.authenticate_user(data.email, data.password)
    if not user:
            raise HTTPException(status_code=401, detail="invalid email or password")
    return {'access_token': security.create_access_token(user['id']),'refresh_token': store.create_refresh_token(user['id']), 'token_type': 'bearer'}   # standard OAuth 2 response shape, so client libraries know how to read it

@router.post("/refresh")
def refresh(data: RefreshIn):
    user_id = store.use_refresh_token(data.refresh_token)
    if user_id is None:
        raise HTTPException(status_code=401, detail= 'Invalid user token')
    return {'access_token': security.create_access_token(user_id), 'refresh_token': store.create_refresh_token(user_id), 'token_type': 'bearer'}
