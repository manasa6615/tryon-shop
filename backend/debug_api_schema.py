"""
Inspect the IDM-VTON Space API schema to verify correct parameter names and types.
Does NOT print HF_TOKEN.
"""
import os, sys
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
HF_TOKEN = os.getenv("HF_TOKEN")

if not HF_TOKEN:
    print("[FATAL] HF_TOKEN missing")
    sys.exit(1)

from gradio_client import Client

print("Connecting to Space and reading API schema...")
client = Client("yisol/IDM-VTON", token=HF_TOKEN)
print("\n=== Space API ===")
client.view_api()
