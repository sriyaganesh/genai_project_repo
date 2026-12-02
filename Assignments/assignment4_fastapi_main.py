# Basic FastAPI app
# File name: assignment4_fastapi_main.py
# Run with: uvicorn assignment4_fastapi_main:app --reload
# Then open: http://127.0.0.1:8000  and the docs at  http://127.0.0.1:8000/docs

from fastapi import FastAPI

app = FastAPI(title="My First FastAPI App", version="1.0")


# Root endpoint: GET /
@app.get("/")
def read_root():
    return {"message": "Welcome to my first FastAPI app!"}


# Path parameter: GET /greet/{name}
@app.get("/greet/{name}")
def greet(name: str):
    return {"message": f"Hello, {name}! Nice to meet you."}


# Query parameters: GET /add?a=5&b=3
@app.get("/add")
def add(a: int, b: int = 0):
    return {"a": a, "b": b, "sum": a + b}
