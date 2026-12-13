from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.core.schema_updates import ensure_workflow_schema
from app.api.v1 import (
    auth,
    deliveries,
    farm_finance,
    farm_records,
    farms,
    notifications,
    orders,
    products,
    reviews,
    shops,
    veterinary,
    wallet,
    weather,
)
from app.services.marketplace_seed import seed_marketplace_if_empty

# Import all models so Base knows about them
from app.models import *  # noqa: F401, F403


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables
    Base.metadata.create_all(bind=engine)
    ensure_workflow_schema(engine)
    if settings.SEED_DEMO_DATA:
        with SessionLocal() as db:
            seed_marketplace_if_empty(db)
    yield
    # Shutdown (if needed)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Harvesta – Farm-to-Table Agri-Tech Platform API",
    lifespan=lifespan,
    redirect_slashes=False,
)

Path("static/profile_pictures").mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router, prefix="/api/v1")
app.include_router(products.router, prefix="/api/v1")
app.include_router(orders.router, prefix="/api/v1")
app.include_router(farms.router, prefix="/api/v1")
app.include_router(deliveries.router, prefix="/api/v1")
app.include_router(shops.router, prefix="/api/v1")
app.include_router(weather.router, prefix="/api/v1")
app.include_router(veterinary.router, prefix="/api/v1")
app.include_router(farm_records.router, prefix="/api/v1")
app.include_router(farm_finance.router, prefix="/api/v1")
app.include_router(notifications.router, prefix="/api/v1")
app.include_router(wallet.router, prefix="/api/v1")
app.include_router(reviews.router, prefix="/api/v1")


@app.get("/")
def root():
    return {
        "message": "Welcome to Harvesta API",
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": settings.APP_NAME}
