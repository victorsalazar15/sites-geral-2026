from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes import accounts, admin, auth, public, subadmin, transactions

app = FastAPI(title="AçaíBank API")

app.include_router(public.router)
app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(transactions.router)
app.include_router(admin.router)
app.include_router(subadmin.router)
app.mount("/downloads", StaticFiles(directory="downloads"), name="downloads")


@app.get("/health")
def health_check():
    return {"status": "ok"}
