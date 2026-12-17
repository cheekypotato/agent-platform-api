from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
users = {1: "Asha", 2: "Ravi"}
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"],
                   allow_methods=["*"], allow_headers=["*"], max_age=600)

@app.get("/users/{user_id}")
def get_user(user_id: int, shout: bool = False):
    if user_id not in users:
        raise HTTPException(status_code=404, detail="user not found")
    name = users[user_id]
    return {"id": user_id, "name": name.upper() if shout else name}

@app.get("/")
def get():
    return {"Welcome to my webpage."}

@app.get("/users")
def get_all(limit: int | None = None):
    return {k:v for i,(k,v) in enumerate(users.items()) if i<limit} if limit is not None else users.items()

@app.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int):
    if user_id not in users:
        raise HTTPException(status_code=404, detail="user not found") 
    del users[user_id]

@app.post("/echo")
def echo(payload: dict):
    return payload
