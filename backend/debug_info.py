"""Quick debug: find shirt product and user photos."""
import sqlite3
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
con = sqlite3.connect(BASE_DIR / "shop.db")
cur = con.cursor()

# Find the shirt product
print("=== Products matching Linen/Button ===")
rows = cur.execute(
    "SELECT id, name, image_url, description FROM products "
    "WHERE name LIKE ? OR name LIKE ?",
    ("%Linen%", "%Button%"),
).fetchall()
for r in rows:
    print(f"  id={r[0]} | name={r[1]}")
    print(f"  image_url={r[2]}")
    print(f"  desc={str(r[3])[:100]}")
    print()

if not rows:
    print("  (no match) — listing all products:")
    all_p = cur.execute("SELECT id, name, image_url FROM products").fetchall()
    for r in all_p:
        print(f"  id={r[0]} | name={r[1]} | url={r[2]}")

print()
print("=== Users with photos ===")
rows2 = cur.execute(
    "SELECT id, photo_1, photo_2, photo_3 FROM users WHERE photo_1 IS NOT NULL"
).fetchall()
for r in rows2:
    print(f"  user_id={r[0]} | photo_1={r[1]} | photo_2={r[2]} | photo_3={r[3]}")
    photo_path = BASE_DIR / "uploads" / str(r[0]) / str(r[1])
    print(f"  photo_1 exists on disk: {photo_path.exists()} ({photo_path})")
    print()

con.close()

print("=== uploads/ directory tree ===")
uploads = BASE_DIR / "uploads"
for f in uploads.rglob("*"):
    if f.is_file():
        print(f"  {f.relative_to(BASE_DIR)}")
