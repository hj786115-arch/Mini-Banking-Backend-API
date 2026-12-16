from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware  # ADDED

from app import models
from app.routes import auth, accounts, transactions, webhook
from app.handlers.exception_handler import register_exception_handlers

app = FastAPI(title="Mini Banking API")

# ADDED: Allow requests from our React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)


@app.get("/", tags=["Health Check"])
def health():
    return {"message": "Banking API is running"}


app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(transactions.router)
app.include_router(webhook.router)
