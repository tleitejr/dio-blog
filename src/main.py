from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config import settings
from src.controllers import account, auth
from src.database import engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title="Swiftbank Educational API",
    version="1.0.0",
    description=(
        "Educational banking API. It is not audited, insured, or suitable for handling real money. "
        "Apply database migrations before starting the service."
    ),
    docs_url="/docs",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(account.router, prefix="/api/v1")


@app.get("/health", tags=["health"], summary="Check API health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
