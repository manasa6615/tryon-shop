"""
End-to-end try-on debug script.
Uses: person = uploads/3/ea4dc8751e26424e9a9c2cc0849b3f07.jpg
      garment = cached uploads/garments/prod_1_6eb6d99c78e151a4a88e6f27202500ca.jpg
Saves result to: debug_out.png
Does NOT print HF_TOKEN.
"""
import os
import shutil
import sys
import traceback
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

HF_TOKEN = os.getenv("HF_TOKEN")

PERSON  = BASE_DIR / "uploads" / "3" / "ea4dc8751e26424e9a9c2cc0849b3f07.jpg"
GARMENT = BASE_DIR / "uploads" / "garments" / "prod_1_6eb6d99c78e151a4a88e6f27202500ca.jpg"
OUT     = BASE_DIR / "debug_out.png"

print("=" * 60)
print("Debug Try-On Runner")
print("=" * 60)
print(f"Person  : {PERSON}  (exists={PERSON.exists()})")
print(f"Garment : {GARMENT}  (exists={GARMENT.exists()})")
print(f"HF_TOKEN: {'SET (not printed)' if HF_TOKEN else 'MISSING!'}")
print()

if not HF_TOKEN:
    print("[FATAL] HF_TOKEN missing from backend/.env — cannot continue.")
    sys.exit(1)
if not PERSON.exists():
    print("[FATAL] Person photo not found.")
    sys.exit(1)
if not GARMENT.exists():
    print("[FATAL] Garment photo not found.")
    sys.exit(1)

try:
    from gradio_client import Client, handle_file
    print("[1/3] gradio_client imported OK")
    print(f"      gradio_client version check...")
    import gradio_client as gc
    print(f"      version = {gc.__version__}")
except ImportError as e:
    print(f"[FATAL] Cannot import gradio_client: {e}")
    sys.exit(1)

try:
    print("[2/3] Creating Client('yisol/IDM-VTON', token=...)...")
    client = Client("yisol/IDM-VTON", token=HF_TOKEN)
    print("      Client created OK")
except Exception:
    print("[FATAL] Client() failed:")
    traceback.print_exc()
    sys.exit(1)

try:
    print("[3/3] Calling predict (this may take 30-90 s)...")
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
        denoise_steps=18,
        seed=42,
        api_name="/tryon",
    )
    print(f"      predict() returned: {result!r}")
except Exception:
    print("[FATAL] predict() failed:")
    traceback.print_exc()
    sys.exit(1)

# Save result
output_file = None
if isinstance(result, (tuple, list)) and len(result) > 0:
    output_file = result[0]
elif isinstance(result, str):
    output_file = result

if not output_file or not Path(output_file).exists():
    print("[FATAL] No output image returned.")
    sys.exit(1)

shutil.copyfile(output_file, OUT)
print()
print("=" * 60)
print(f"SUCCESS — result saved to: {OUT}")
print("=" * 60)
