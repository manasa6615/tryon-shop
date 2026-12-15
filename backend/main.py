import os
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text

# Import database initialization, dependencies, and routers
from db import IS_SQLITE, init_db, get_db
import auth
import products
import profile
import tryon
from seed import seed_products

# Ensure directory paths for private user uploads and generated try-on results
BASE_DIR = Path(__file__).resolve().parent
UPLOADS_DIR = BASE_DIR / "uploads"
RESULTS_DIR = BASE_DIR / "results"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager runs before the app starts accepting requests.
    Validates secrets, initializes SQLite database tables, and verifies directories.
    """
    # 1. Refuse to start if JWT_SECRET is missing or empty
    jwt_secret = os.getenv("JWT_SECRET")
    if not jwt_secret or not jwt_secret.strip():
        raise RuntimeError("FATAL: Refusing to start because JWT_SECRET is missing from backend/.env")

    # 2. Initialize local SQLite tables & seed sample products if empty
    #    (Postgres deployments are managed via Alembic migrations and seed.py)
    if IS_SQLITE:
        init_db()
        print("[INFO] SQLite database initialized successfully (tables created if not present).")
        seed_products()
    print(f"[INFO] Uploads directory ready at: {UPLOADS_DIR}")
    print(f"[INFO] Results directory ready at: {RESULTS_DIR}")

    yield
    # Shutdown actions (if any) can be placed here
    print("[INFO] Application shutting down.")


# -----------------------------------------------------------------------------
# FastAPI Application Setup
# -----------------------------------------------------------------------------
app = FastAPI(
    title="TryOn Shop API",
    description="Virtual Try-On E-Commerce API powered by FastAPI & Hugging Face",
    version="1.0.0",
    root_path="/api",
    lifespan=lifespan,
)

# -----------------------------------------------------------------------------
# Cross-Origin Resource Sharing (CORS) Setup
# -----------------------------------------------------------------------------
# Allows the Next.js frontend (running at http://localhost:3000) to communicate
# with this FastAPI backend without browser CORS blocking.
local_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
configured_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv("FRONTEND_ORIGINS", "").split(",")
    if origin.strip()
]
origins = list(dict.fromkeys([*local_origins, *configured_origins]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(auth.router)
app.include_router(products.router)
app.include_router(profile.router)
app.include_router(tryon.router)
from commerce import cart_router, wishlist_router, orders_router
app.include_router(cart_router)
app.include_router(wishlist_router)
app.include_router(orders_router)


# -----------------------------------------------------------------------------
# Root & Health Endpoints
# -----------------------------------------------------------------------------
@app.get("/")
def read_root():
    """
    Root endpoint for easy sanity check by students and developers.
    """
    return {
        "status": "online",
        "service": "TryOn Shop FastAPI Backend",
        "docs_url": "/docs",
        "allowed_origins": origins,
    }


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    """
    Health check endpoint to verify database connectivity.
    """
    try:
        # Simple test query to ensure SQLite connection is healthy
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as exc:
        db_status = f"error: {str(exc)}"

    return {
        "status": "healthy",
        "database": db_status,
        "uploads_dir_exists": UPLOADS_DIR.exists(),
        "results_dir_exists": RESULTS_DIR.exists(),
    }
