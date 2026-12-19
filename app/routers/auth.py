from fastapi import APIRouter, HTTPException
from app.schemas import UserCreate, UserOut
from app import security, store

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", status_code=201)
def register(data: UserCreate) -> UserOut:
    password_hash = security.hash_password(password= data.password)
    user = store.create_user(data.email, password_hash)
    if not user:
        raise HTTPException(status_code=409, detail='email already registered')
    return user