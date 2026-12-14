"""
Debug try-on v4 — Try submit() to get the job URL for more debug info.
Also convert person image to RGB PNG before sending.
Does NOT print HF_TOKEN.
"""
import os, sys, shutil, traceback, time
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
HF_TOKEN = os.getenv("HF_TOKEN")

PERSON  = BASE_DIR / "uploads" / "3" / "ea4dc8751e26424e9a9c2cc0849b3f07.jpg"
GARMENT = BASE_DIR / "uploads" / "garments" / "prod_1_6eb6d99c78e151a4a88e6f27202500ca.jpg"
OUT     = BASE_DIR / "debug_out.png"

# Convert person image to RGB PNG to rule out JPEG/mode issues
try:
    from PIL import Image
    with Image.open(PERSON) as im:
        print(f"Person image: mode={im.mode} size={im.size}")
        if im.mode != "RGB":
            im = im.convert("RGB")
        person_png = BASE_DIR / "debug_person_rgb.png"
        im.save(person_png, "PNG")
        print(f"Saved RGB copy to {person_png}")
        USE_PERSON = person_png
    with Image.open(GARMENT) as g:
        print(f"Garment image: mode={g.mode} size={g.size}")
        USE_GARMENT = GARMENT
except ImportError:
    print("PIL not installed — using original files")
    USE_PERSON = PERSON
    USE_GARMENT = GARMENT

if not HF_TOKEN:
    print("[FATAL] HF_TOKEN missing"); sys.exit(1)

from gradio_client import Client, handle_file

print("\nConnecting...")
client = Client("yisol/IDM-VTON", token=HF_TOKEN)
print("Connected.\n")

print(f"Using person : {USE_PERSON}")
print(f"Using garment: {USE_GARMENT}")
print("Submitting job...")

try:
    job = client.submit(
        dict={
            "background": handle_file(str(USE_PERSON)),
            "layers": [],
            "composite": None,
        },
        garm_img=handle_file(str(USE_GARMENT)),
        garment_des="Classic Linen Button-Down Shirt",
        is_checked=True,
        is_checked_crop=False,
        denoise_steps=30,
        seed=42,
        api_name="/tryon",
    )
    print(f"Job submitted. Status URL: {getattr(job, 'communicator', None)}")

    # Poll for up to 3 minutes
    for i in range(36):
        time.sleep(5)
        try:
            status = job.status()
            print(f"  [{i*5}s] status={status.code}  queue_pos={getattr(status, 'rank', '?')}")
            if hasattr(status, 'progress_data') and status.progress_data:
                print(f"         progress={status.progress_data}")
            if str(status.code) in ("COMPLETE", "FINISHED"):
                break
            if str(status.code) == "ERROR":
                print(f"  ERROR details: {status}")
                break
        except Exception as poll_err:
            print(f"  poll error: {poll_err}")

    print("\nCalling result()...")
    result = job.result(timeout=30)
    print(f"Result: {result!r}")
    out = result[0] if isinstance(result, (list, tuple)) else result
    if out and Path(out).exists():
        shutil.copyfile(out, OUT)
        print(f"\nSUCCESS — saved to {OUT}")
        sys.exit(0)
    else:
        print("[FATAL] No output file.")
        sys.exit(1)

except Exception:
    print("[FATAL] Job failed:")
    traceback.print_exc()
    sys.exit(1)
