# this file groups all the endpoints related to /users
# never directly sees the DB, only calls the functions related to it via the store

from fastapi import APIRouter, HTTPException
from app import store

from app.schemas import UserCreate, UserOut
router = APIRouter(prefix="/users", tags=["users"])

@router.get("")
def list_users(limit: int | None = None) -> list[UserOut]:
    return store.list_users(limit)

# NOTE : FastAPI checks routes in declaration order. so if /me was below /{user_id}, we will get error that can't pass str as int
@router.get("/me")
def me():
    return {"Hehe gotchu"}

@router.get("/{user_id}")
def get_user(user_id: int) -> UserOut:
    user = store.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail= 'user not found')
    return user


@router.delete("/{user_id}", status_code=204)   #status_code is mentioned to change the default successful status_code from 200 for DELETE requests
def delete_user(user_id: int):
    deleted = store.delete_user(user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail='user not found')
    