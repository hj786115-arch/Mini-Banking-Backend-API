from fastapi import FastAPI
from app.routes import users, accounts

app = FastAPI(title="Mini Banking API")


@app.get("/", tags=["Health Check"])
def health():
    return {"message": "Banking API is running"}


app.include_router(users.router)
app.include_router(accounts.router)
