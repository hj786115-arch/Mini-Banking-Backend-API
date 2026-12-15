from fastapi import FastAPI
from app import models
from app.routes import auth, accounts, transactions, webhook
from app.handlers.exception_handler import register_exception_handlers

app = FastAPI(title="Mini Banking API")

register_exception_handlers(app)


@app.get("/", tags=["Health Check"])
def health():
    return {"message": "Banking API is running"}


app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(transactions.router)
app.include_router(webhook.router)
