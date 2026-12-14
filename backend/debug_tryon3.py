"""
Debug try-on v3 — fixed:
  1. denoise_steps=30 (Space minimum is 20, we were sending 18)
  2. Person image uploaded via handle_file (local path is fine — gradio_client uploads it)
  3. Garment from cached local file

Does NOT print HF_TOKEN.
"""
import os, sys, shutil, traceback
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
HF_TOKEN = os.getenv("HF_TOKEN")

PERSON  = BASE_DIR / "uploads" / "3" / "ea4dc8751e26424e9a9c2cc0849b3f07.jpg"
GARMENT = BASE_DIR / "uploads" / "garments" / "prod_1_6eb6d99c78e151a4a88e6f27202500ca.jpg"
OUT     = BASE_DIR / "debug_out.png"

if not HF_TOKEN:
    print("[FATAL] HF_TOKEN missing"); sys.exit(1)
if not PERSON.exists():
    print(f"[FATAL] Person not found: {PERSON}"); sys.exit(1)
if not GARMENT.exists():
    print(f"[FATAL] Garment not found: {GARMENT}"); sys.exit(1)

from gradio_client import Client, handle_file

print("Connecting...")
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
        denoise_steps=30,   # FIX: was 18, Space minimum is 20
        seed=42,
        api_name="/tryon",
    )
    print(f"Result: {result!r}")
    out = result[0] if isinstance(result, (list, tuple)) else result
    if out and Path(out).exists():
        shutil.copyfile(out, OUT)
        print(f"\nSUCCESS — saved to: {OUT}")
        sys.exit(0)
    else:
        print("[FATAL] Result path missing or doesn't exist.")
        sys.exit(1)
except Exception:
    print("[FATAL] predict() failed:")
    traceback.print_exc()
    sys.exit(1)
