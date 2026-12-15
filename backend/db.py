import os
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import (
    create_engine,
    Column,
    Index,
    Integer,
    String,
    Float,
    Boolean,
    Text,
    DateTime,
    ForeignKey,
    JSON,
    text,
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from sqlalchemy.pool import NullPool

# -----------------------------------------------------------------------------
# 1. Environment & Configuration
# -----------------------------------------------------------------------------
# Locate and load the backend/.env file so DATABASE_URL is available
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def normalize_database_url(url: str) -> str:
    """Ensure Postgres URLs use the psycopg v3 SQLAlchemy dialect."""
    cleaned = (url or "").strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def get_migration_database_url() -> str:
    """
    Return the direct (non-pooled) database URL for Alembic migrations when
    available (DIRECT_URL / DATABASE_URL_UNPOOLED / POSTGRES_URL_NON_POOLING),
    falling back to DATABASE_URL or local SQLite.
    """
    raw = (
        os.getenv("DIRECT_URL")
        or os.getenv("DATABASE_URL_UNPOOLED")
        or os.getenv("POSTGRES_URL_NON_POOLING")
        or os.getenv("DATABASE_URL")
        or "sqlite:///./shop.db"
    )
    return normalize_database_url(raw)


DATABASE_URL = normalize_database_url(os.getenv("DATABASE_URL", "sqlite:///./shop.db"))
IS_SQLITE = DATABASE_URL.startswith("sqlite")

# -----------------------------------------------------------------------------
# 2. SQLAlchemy Engine & Session
# -----------------------------------------------------------------------------
if IS_SQLITE:
    # check_same_thread=False allows FastAPI to interact across threads in SQLite
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
elif "-pooler" in DATABASE_URL or os.getenv("VERCEL"):
    # Serverless / Neon PgBouncer pooled URL: let Neon's pooler manage connections
    engine = create_engine(
        DATABASE_URL,
        poolclass=NullPool,
        connect_args={"connect_timeout": 10},
    )
else:
    # Direct Postgres connection: test stale connections after Neon scale-to-zero
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        connect_args={"connect_timeout": 10},
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for all database models
Base = declarative_base()


# -----------------------------------------------------------------------------
# 3. Database Models
# -----------------------------------------------------------------------------
class User(Base):
    """
    Stores registered user profile, body measurements, and private body photo paths.
    Note: Body photos are private and only accessible by the owner.
    """
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    password_hash = Column(String(255), nullable=False)

    # Body measurements in centimeters (for size recommendation)
    height_cm = Column(Float, nullable=True)
    chest_cm = Column(Float, nullable=True)
    waist_cm = Column(Float, nullable=True)
    hips_cm = Column(Float, nullable=True)
    shoulder_cm = Column(Float, nullable=True)

    # Stored filenames/paths for user body photos (private)
    photo_1 = Column(String(255), nullable=True)
    photo_2 = Column(String(255), nullable=True)
    photo_3 = Column(String(255), nullable=True)

    # Explicit consent flag for using body photos in AI try-on
    photo_consent = Column(Boolean, default=False, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    tryon_jobs = relationship("TryonJob", back_populates="user", cascade="all, delete-orphan")
    cart_items = relationship("CartItem", back_populates="user", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")
    wishlist_items = relationship("WishlistItem", back_populates="user", cascade="all, delete-orphan")


class Product(Base):
    """
    Stores catalog products with real apparel photos.
    Products are real clothes (never AI generated garments).
    Categories allowed: upper_body | lower_body | dress
    """
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=False)  # 'upper_body' | 'lower_body' | 'dress'
    price = Column(Float, nullable=False)
    sizes = Column(JSON, nullable=False, default=list)  # e.g., ["XS", "S", "M", "L", "XL"]
    size_chart = Column(JSON, nullable=True)  # JSON mapping of sizes to body measurements
    image_url = Column(String(500), nullable=False)  # Real product photo URL / path
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    tryon_jobs = relationship("TryonJob", back_populates="product", cascade="all, delete-orphan")
    cart_items = relationship("CartItem", back_populates="product", cascade="all, delete-orphan")
    wishlist_items = relationship("WishlistItem", back_populates="product", cascade="all, delete-orphan")


class TryonJob(Base):
    """
    Tracks virtual try-on inference requests.
    Status lifecycle: queued -> running -> done | failed
    """
    __tablename__ = "tryon_jobs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True)

    # The user photo chosen for this try-on run (e.g. 'photo_1' or specific filename)
    photo_name = Column(String(255), nullable=False)
    # Garment image path or URL used as input
    garment_file = Column(String(500), nullable=False)

    # Status: 'queued', 'running', 'done', 'failed'
    status = Column(String(50), default="queued", nullable=False)
    # Resulting generated image path or URL
    result_file = Column(String(500), nullable=True)
    # Friendly error message shown to the user when the job fails
    error = Column(Text, nullable=True)
    # Short technical reason for debugging (exception type + first 200 chars of message).
    # Never contains HF_TOKEN or other secrets. Returned as 'debug_error' in the API.
    debug_error = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    # Relationships
    user = relationship("User", back_populates="tryon_jobs")
    product = relationship("Product", back_populates="tryon_jobs")

    __table_args__ = (
        Index(
            "ix_tryon_jobs_one_active_per_user",
            "user_id",
            unique=True,
            sqlite_where=text("status IN ('queued', 'running', 'pending')"),
            postgresql_where=text("status IN ('queued', 'running', 'pending')"),
        ),
    )


class CartItem(Base):
    """
    Shopping cart item linked to an authenticated user and specific product size.
    """
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    size = Column(String(20), nullable=False)
    quantity = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="cart_items")
    product = relationship("Product", back_populates="cart_items")


class Order(Base):
    """
    Completed mock purchase order storing total amount and shipping details.
    """
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    total_amount = Column(Float, nullable=False)
    status = Column(String(50), default="completed", nullable=False)
    shipping_address = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    """
    Snapshot of a purchased product inside an order.
    """
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    product_name = Column(String(255), nullable=False)
    product_image = Column(String(500), nullable=False)
    size = Column(String(20), nullable=False)
    price = Column(Float, nullable=False)
    quantity = Column(Integer, default=1, nullable=False)

    # Relationships
    order = relationship("Order", back_populates="items")
    product = relationship("Product")


class WishlistItem(Base):
    """
    User wishlist / saved item.
    """
    __tablename__ = "wishlist"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="wishlist_items")
    product = relationship("Product", back_populates="wishlist_items")


# -----------------------------------------------------------------------------
# 4. Database Helper Functions
# -----------------------------------------------------------------------------
def init_db():
    """
    Creates all tables in SQLite database if they do not exist yet.
    Safe to call multiple times.
    """
    Base.metadata.create_all(bind=engine)


def get_db():
    """
    FastAPI dependency that yields an independent database session per request
    and ensures the session is closed cleanly when the request finishes.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
