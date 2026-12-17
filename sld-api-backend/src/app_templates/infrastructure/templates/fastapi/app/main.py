from fastapi import FastAPI

app = FastAPI(title="__APP_NAME__")


@app.get("/")
def hello() -> dict[str, str]:
    return {"message": "Hello from __APP_NAME__"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
