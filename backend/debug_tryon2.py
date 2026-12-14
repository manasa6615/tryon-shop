"""
Debug try-on v2 — test passing person image as URL and garment as URL
to isolate whether file upload is the issue.
Does NOT print HF_TOKEN.
"""
import os, sys, shutil, traceback
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
HF_TOKEN = os.getenv("HF_TOKEN")

PERSON_PATH  = BASE_DIR / "uploads" / "3" / "ea4dc8751e26424e9a9c2cc0849b3f07.jpg"
GARMENT_URL  = "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?auto=format&fit=crop&w=800&q=80"
OUT = BASE_DIR / "debug_out.png"

if not HF_TOKEN:
    print("[FATAL] HF_TOKEN missing")
    sys.exit(1)

from gradio_client import Client, handle_file

print("Connecting...")
client = Client("yisol/IDM-VTON", token=HF_TOKEN, verbose=True)
print("Connected.\n")

# --- Attempt 1: person as local file, garment as URL ---
print("=== Attempt 1: person=local file, garment=URL ===")
try:
    result = client.predict(
        dict={
            "background": handle_file(str(PERSON_PATH)),
            "layers": [],
            "composite": None,
        },
        garm_img=handle_file(GARMENT_URL),
        garment_des="Classic Linen Button-Down Shirt",
        is_checked=True,
        is_checked_crop=False,
        denoise_steps=18,
        seed=42,
        api_name="/tryon",
    )
    print(f"  SUCCESS: result={result!r}")
    out = result[0] if isinstance(result, (list, tuple)) else result
    if out and Path(out).exists():
        shutil.copyfile(out, OUT)
        print(f"  Saved to {OUT}")
    sys.exit(0)
except Exception as e:
    print(f"  FAILED: {type(e).__name__}: {e}")
    traceback.print_exc()

print()

# --- Attempt 2: both as URLs ---
print("=== Attempt 2: both person and garment as URLs ===")
PERSON_URL = "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=800&q=80"
try:
    result = client.predict(
        dict={
            "background": handle_file(PERSON_URL),
            "layers": [],
            "composite": None,
        },
        garm_img=handle_file(GARMENT_URL),
        garment_des="Classic Linen Button-Down Shirt",
        is_checked=True,
        is_checked_crop=False,
        denoise_steps=18,
        seed=42,
        api_name="/tryon",
    )
    print(f"  SUCCESS: result={result!r}")
    out = result[0] if isinstance(result, (list, tuple)) else result
    if out and Path(out).exists():
        shutil.copyfile(out, OUT)
        print(f"  Saved to {OUT}")
    sys.exit(0)
except Exception as e:
    print(f"  FAILED: {type(e).__name__}: {e}")
    traceback.print_exc()

print()
print("Both attempts failed.")
sys.exit(1)
