"""
Debug try-on v5 — using user 7's VALID photo (378 KB PNG).
User 3's photo is corrupted (32 bytes, truncated JPEG).
Does NOT print HF_TOKEN.
"""
import os, sys, shutil, traceback
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
HF_TOKEN = os.getenv("HF_TOKEN")

PERSON  = BASE_DIR / "uploads" / "7" / "193650ea16ab4dcc86f7ef06ac221f9b.png"
GARMENT = BASE_DIR / "uploads" / "garments" / "prod_1_6eb6d99c78e151a4a88e6f27202500ca.jpg"
OUT     = BASE_DIR / "debug_out.png"

print(f"Person  : {PERSON}  size={PERSON.stat().st_size} bytes  exists={PERSON.exists()}")
print(f"Garment : {GARMENT}  size={GARMENT.stat().st_size} bytes  exists={GARMENT.exists()}")
print(f"HF_TOKEN: {'SET' if HF_TOKEN else 'MISSING'}")

if not HF_TOKEN: sys.exit(1)

from gradio_client import Client, handle_file

print("\nConnecting to yisol/IDM-VTON...")
client = Client("yisol/IDM-VTON", token=HF_TOKEN)
print("Connected.\n")

print("Calling predict (denoise_steps=30, seed=42)...")
try:
    result = client.predict(
        dict={
            "background": handle_file(str(PERSON)),
            "layers": [],
            "composite": None,
        },
        garm_img=handle_file(str(GARMENT)),
        garment_des="Classic Linen Button-Down Shirt",
        is_checked=True,
        is_checked_crop=False,
        denoise_steps=30,
        seed=42,
        api_name="/tryon",
    )
    print(f"Raw result: {result!r}")
    out = result[0] if isinstance(result, (list, tuple)) else result
    if out and Path(out).exists():
        shutil.copyfile(out, OUT)
        print(f"\nSUCCESS — saved to: {OUT}")
        sys.exit(0)
    else:
        print("[FATAL] No output image returned.")
        sys.exit(1)
except Exception:
    print("[FATAL] predict() failed:")
    traceback.print_exc()
    sys.exit(1)
