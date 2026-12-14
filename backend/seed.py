import os
from pathlib import Path
from dotenv import load_dotenv

# Ensure .env is loaded before importing db
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

from db import init_db, SessionLocal, Product


# -----------------------------------------------------------------------------
# 12 Sample Real Garments Dataset
# 4 upper_body, 4 lower_body, 4 dress
# Each includes size options and a size_chart per size (chest, waist, hips in cm)
# -----------------------------------------------------------------------------
SAMPLE_PRODUCTS = [
    # -------------------------------------------------------------------------
    # UPPER BODY (4 products)
    # -------------------------------------------------------------------------
    {
        "name": "Classic Linen Button-Down Shirt",
        "description": "Breathable 100% pure linen casual shirt with spread collar and mother-of-pearl buttons. Ideal for warm weather.",
        "category": "upper_body",
        "price": 59.99,
        "sizes": ["S", "M", "L", "XL"],
        "size_chart": {
            "S": {"chest": 92.0, "waist": 76.0, "hips": 94.0},
            "M": {"chest": 98.0, "waist": 82.0, "hips": 100.0},
            "L": {"chest": 106.0, "waist": 90.0, "hips": 108.0},
            "XL": {"chest": 114.0, "waist": 98.0, "hips": 116.0},
        },
        "image_url": "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?auto=format&fit=crop&w=800&q=80",
    },
    {
        "name": "Tailored Wool Blend Blazer",
        "description": "Sophisticated single-breasted structured blazer crafted from Italian wool blend with notch lapels and full satin lining.",
        "category": "upper_body",
        "price": 149.99,
        "sizes": ["S", "M", "L", "XL"],
        "size_chart": {
            "S": {"chest": 94.0, "waist": 78.0, "hips": 96.0},
            "M": {"chest": 100.0, "waist": 84.0, "hips": 102.0},
            "L": {"chest": 108.0, "waist": 92.0, "hips": 110.0},
            "XL": {"chest": 116.0, "waist": 100.0, "hips": 118.0},
        },
        "image_url": "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?auto=format&fit=crop&w=800&q=80",
    },
    {
        "name": "Relaxed Cotton Crewneck T-Shirt",
        "description": "Heavyweight 220 GSM combed organic cotton t-shirt with ribbed collar and drop-shoulder relaxed fit.",
        "category": "upper_body",
        "price": 28.00,
        "sizes": ["XS", "S", "M", "L", "XL"],
        "size_chart": {
            "XS": {"chest": 86.0, "waist": 70.0, "hips": 88.0},
            "S": {"chest": 92.0, "waist": 76.0, "hips": 94.0},
            "M": {"chest": 98.0, "waist": 82.0, "hips": 100.0},
            "L": {"chest": 106.0, "waist": 90.0, "hips": 108.0},
            "XL": {"chest": 114.0, "waist": 98.0, "hips": 116.0},
        },
        "image_url": "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?auto=format&fit=crop&w=800&q=80",
    },
    {
        "name": "Cable-Knit Wool Crewneck Sweater",
        "description": "Cozy heritage cable-knit knitwear woven from warm merino wool with ribbed cuffs and hem.",
        "category": "upper_body",
        "price": 110.00,
        "sizes": ["S", "M", "L", "XL"],
        "size_chart": {
            "S": {"chest": 92.0, "waist": 76.0, "hips": 94.0},
            "M": {"chest": 98.0, "waist": 82.0, "hips": 100.0},
            "L": {"chest": 106.0, "waist": 90.0, "hips": 108.0},
            "XL": {"chest": 114.0, "waist": 98.0, "hips": 116.0},
        },
        "image_url": "https://images.unsplash.com/photo-1620799140408-edc6dcb6d633?auto=format&fit=crop&w=800&q=80",
    },

    # -------------------------------------------------------------------------
    # LOWER BODY (4 products)
    # -------------------------------------------------------------------------
    {
        "name": "High-Rise Wide-Leg Denim Jeans",
        "description": "Classic vintage washed rigid 13oz cotton denim jeans with flattering high-rise contour and wide straight leg.",
        "category": "lower_body",
        "price": 79.99,
        "sizes": ["XS", "S", "M", "L"],
        "size_chart": {
            "XS": {"chest": 86.0, "waist": 64.0, "hips": 90.0},
            "S": {"chest": 92.0, "waist": 68.0, "hips": 94.0},
            "M": {"chest": 98.0, "waist": 74.0, "hips": 100.0},
            "L": {"chest": 106.0, "waist": 80.0, "hips": 106.0},
        },
        "image_url": "https://images.unsplash.com/photo-1541099649105-f69ad21f3246?auto=format&fit=crop&w=800&q=80",
    },
    {
        "name": "Pleated Tailored Chino Trousers",
        "description": "Smart casual pleated front cotton-twill chinos with pressed crease, slash side pockets, and tapered ankles.",
        "category": "lower_body",
        "price": 68.50,
        "sizes": ["S", "M", "L", "XL"],
        "size_chart": {
            "S": {"chest": 92.0, "waist": 76.0, "hips": 96.0},
            "M": {"chest": 98.0, "waist": 82.0, "hips": 102.0},
            "L": {"chest": 106.0, "waist": 90.0, "hips": 110.0},
            "XL": {"chest": 114.0, "waist": 98.0, "hips": 118.0},
        },
        "image_url": "https://images.unsplash.com/photo-1624378439575-d8705ad7ae80?auto=format&fit=crop&w=800&q=80",
    },
    {
        "name": "Casual Drawstring Linen Pants",
        "description": "Lightweight breathable linen-cotton blend lounge trousers with elasticated drawstring waist and relaxed fit.",
        "category": "lower_body",
        "price": 49.00,
        "sizes": ["S", "M", "L", "XL"],
        "size_chart": {
            "S": {"chest": 92.0, "waist": 74.0, "hips": 96.0},
            "M": {"chest": 98.0, "waist": 80.0, "hips": 102.0},
            "L": {"chest": 106.0, "waist": 88.0, "hips": 110.0},
            "XL": {"chest": 114.0, "waist": 96.0, "hips": 118.0},
        },
        "image_url": "https://images.unsplash.com/photo-1506629082955-511b1aa562c8?auto=format&fit=crop&w=800&q=80",
    },
    {
        "name": "Slim-Fit Utility Cargo Trousers",
        "description": "Durable cotton-stretch cargo trousers featuring articulated knee stitching, dual utility flap pockets, and zip fly.",
        "category": "lower_body",
        "price": 64.00,
        "sizes": ["S", "M", "L", "XL"],
        "size_chart": {
            "S": {"chest": 92.0, "waist": 76.0, "hips": 96.0},
            "M": {"chest": 98.0, "waist": 82.0, "hips": 102.0},
            "L": {"chest": 106.0, "waist": 90.0, "hips": 110.0},
            "XL": {"chest": 114.0, "waist": 98.0, "hips": 118.0},
        },
        "image_url": "https://images.unsplash.com/photo-1517445312882-bc9910d016b7?auto=format&fit=crop&w=800&q=80",
    },

    # -------------------------------------------------------------------------
    # DRESS (4 products)
    # -------------------------------------------------------------------------
    {
        "name": "Floral Silk Slip Dress",
        "description": "Elegant bias-cut mulberry silk slip dress with delicate floral print, adjustable spaghetti straps, and cowl neckline.",
        "category": "dress",
        "price": 125.00,
        "sizes": ["XS", "S", "M", "L"],
        "size_chart": {
            "XS": {"chest": 84.0, "waist": 64.0, "hips": 90.0},
            "S": {"chest": 88.0, "waist": 68.0, "hips": 94.0},
            "M": {"chest": 94.0, "waist": 74.0, "hips": 100.0},
            "L": {"chest": 102.0, "waist": 82.0, "hips": 108.0},
        },
        "image_url": "https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?auto=format&fit=crop&w=800&q=80",
    },
    {
        "name": "A-Line Wrap Midi Dress",
        "description": "Versatile tie-waist wrap midi dress in lightweight viscose fabric with flattering V-neckline and flutter short sleeves.",
        "category": "dress",
        "price": 89.00,
        "sizes": ["S", "M", "L", "XL"],
        "size_chart": {
            "S": {"chest": 88.0, "waist": 70.0, "hips": 94.0},
            "M": {"chest": 94.0, "waist": 76.0, "hips": 100.0},
            "L": {"chest": 102.0, "waist": 84.0, "hips": 108.0},
            "XL": {"chest": 110.0, "waist": 92.0, "hips": 116.0},
        },
        "image_url": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?auto=format&fit=crop&w=800&q=80",
    },
    {
        "name": "Pleated Evening Maxi Dress",
        "description": "Floor-sweeping Grecian style evening gown featuring knife-pleated chiffon, banded empire waistline, and halter neck.",
        "category": "dress",
        "price": 165.00,
        "sizes": ["XS", "S", "M", "L"],
        "size_chart": {
            "XS": {"chest": 84.0, "waist": 64.0, "hips": 90.0},
            "S": {"chest": 88.0, "waist": 68.0, "hips": 94.0},
            "M": {"chest": 94.0, "waist": 74.0, "hips": 100.0},
            "L": {"chest": 102.0, "waist": 82.0, "hips": 108.0},
        },
        "image_url": "https://images.unsplash.com/photo-1566174053879-31528523f8ae?auto=format&fit=crop&w=800&q=80",
    },
    {
        "name": "Tiered Bohemian Cotton Sundress",
        "description": "Airy organic cotton poplin sundress with smocked bodice, tiered ruffle midi skirt, and romantic tie shoulders.",
        "category": "dress",
        "price": 55.00,
        "sizes": ["S", "M", "L", "XL"],
        "size_chart": {
            "S": {"chest": 88.0, "waist": 70.0, "hips": 94.0},
            "M": {"chest": 94.0, "waist": 76.0, "hips": 100.0},
            "L": {"chest": 102.0, "waist": 84.0, "hips": 108.0},
            "XL": {"chest": 110.0, "waist": 92.0, "hips": 116.0},
        },
        "image_url": "https://images.unsplash.com/photo-1515372039744-b8f02a3ae446?auto=format&fit=crop&w=800&q=80",
    },
]


def seed_products(db=None):
    """
    Inserts 12 sample real products into SQLite database ONLY IF the products table is empty.
    Safe to call during app startup or as a standalone CLI script.
    """
    close_when_done = False
    if db is None:
        init_db()
        db = SessionLocal()
        close_when_done = True

    try:
        # Check current count
        existing_count = db.query(Product).count()
        if existing_count > 0:
            print(f"[INFO] Products table already contains {existing_count} items. Skipping seed.")
            return False

        print("[INFO] Products table is empty. Seeding 12 sample clothing products...")
        for item in SAMPLE_PRODUCTS:
            product = Product(
                name=item["name"],
                description=item["description"],
                category=item["category"],
                price=item["price"],
                sizes=item["sizes"],
                size_chart=item["size_chart"],
                image_url=item["image_url"],
            )
            db.add(product)

        db.commit()
        print("[SUCCESS] Successfully inserted 12 products (4 upper_body, 4 lower_body, 4 dress).")
        return True
    finally:
        if close_when_done:
            db.close()


if __name__ == "__main__":
    seed_products()
