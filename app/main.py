# this file creates the app, adds middleware, includes routers
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import notes,users

app = FastAPI()

app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["*"], allow_headers=["*"], max_age=600)

app.include_router(users.router, prefix="/api/v1")
app.include_router(notes.router, prefix="/api/v1")

@app.get("/")
def root():
    return {"Welcome to my homepage"}

@app.post("/echo", status_code=201)
def echo(payload: dict):
    return payload 