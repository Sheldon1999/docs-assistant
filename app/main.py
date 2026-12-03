from fastapi import FastAPI

from app.routers import ask, admin

app = FastAPI()
app.include_router(ask.router)
app.include_router(admin.router)

@app.get("/health")
def health():
    return {"status": "ok"}