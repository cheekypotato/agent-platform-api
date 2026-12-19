# this file creates the app, adds middleware, includes routers
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import notes, users, auth
import asyncio, time

app = FastAPI()

app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["*"], allow_headers=["*"], max_age=600)

app.include_router(users.router, prefix="/api/v1")
app.include_router(notes.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")

@app.get("/")
def root():
    return {"Welcome to my homepage"}

@app.post("/echo", status_code=201)
def echo(payload: dict):
    return payload

@app.get("/slow-blocking")
async def slow_blocking():
    time.sleep(2)
    return ('done')

@app.get("/slow-async")
async def slow_async():
    await asyncio.sleep(2)
    return ('done')

@app.get("/slow-def")
def slow_def():
    time.sleep(2)
    return ('done')
