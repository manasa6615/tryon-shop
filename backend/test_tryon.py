import argparse
import os
import shutil
import sys
from pathlib import Path

# Load environment variables from backend/.env
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Project rule: Read HF_TOKEN from .env only. Never hardcode or print it!
HF_TOKEN = os.getenv("HF_TOKEN")


def main():
    parser = argparse.ArgumentParser(
        description="Standalone Virtual Try-On tester using Hugging Face IDM-VTON."
    )
    parser.add_argument(
        "person",
        type=str,
        help="Path to the person's photo (e.g., person.jpg)",
    )
    parser.add_argument(
        "garment",
        type=str,
        help="Path to the garment's flat-lay photo (e.g., shirt.jpg)",
    )
    parser.add_argument(
        "--desc",
        type=str,
        default="A stylish clothing garment",
        help="Optional text description of the garment (default: 'A stylish clothing garment')",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default="out.png",
        help="Path where the output image will be saved (default: 'out.png')",
    )

    args = parser.parse_args()

    # -------------------------------------------------------------------------
    # 1. Validate HF_TOKEN
    # -------------------------------------------------------------------------
    if not HF_TOKEN or not HF_TOKEN.strip():
        print("\n" + "=" * 65, file=sys.stderr)
        print("[ERROR] Hugging Face token (HF_TOKEN) is missing in backend/.env!", file=sys.stderr)
        print("=" * 65, file=sys.stderr)
        print("To fix this:", file=sys.stderr)
        print("  1. Open the file `backend/.env`", file=sys.stderr)
        print("  2. Add your Hugging Face User Access Token:", file=sys.stderr)
        print("     HF_TOKEN=hf_your_token_here", file=sys.stderr)
        print("  3. Run this script again.", file=sys.stderr)
        print("=" * 65 + "\n", file=sys.stderr)
        sys.exit(1)

    # -------------------------------------------------------------------------
    # 2. Validate input image files
    # -------------------------------------------------------------------------
    person_path = Path(args.person).resolve()
    garment_path = Path(args.garment).resolve()
    output_path = Path(args.output).resolve()

    if not person_path.exists() or not person_path.is_file():
        print(f"[ERROR] Person image file not found at: {person_path}", file=sys.stderr)
        sys.exit(1)

    if not garment_path.exists() or not garment_path.is_file():
        print(f"[ERROR] Garment image file not found at: {garment_path}", file=sys.stderr)
        sys.exit(1)

    print("-" * 65)
    print("Virtual Try-On Standalone Test")
    print(f"Person Image : {person_path.name}")
    print(f"Garment Image: {garment_path.name}")
    print(f"Description  : {args.desc}")
    print(f"Output Target: {output_path.name}")
    print("-" * 65)
    print("[1/3] Connecting to Hugging Face Space 'yisol/IDM-VTON'...")

    try:
        from gradio_client import Client, handle_file
    except ImportError:
        print("[ERROR] gradio_client is not installed. Run `pip install gradio_client` first.", file=sys.stderr)
        sys.exit(1)

    try:
        # Initialize Gradio Client with token read from .env
        # gradio_client 2.x uses `token=` (not the old `hf_token=`)
        client = Client("yisol/IDM-VTON", token=HF_TOKEN)
        print("[2/3] Connected. Submitting inference request (denoise_steps=18, seed=42)...")

        # Execute prediction with IDM-VTON parameters
        result = client.predict(
            dict={
                "background": handle_file(str(person_path)),
                "layers": [],
                "composite": None,
            },
            garm_img=handle_file(str(garment_path)),
            garment_des=args.desc,
            is_checked=True,
            is_checked_crop=False,
            denoise_steps=30,   # Space minimum is 20; 30 is the Space's own default
            seed=42,
            api_name="/tryon",
        )

        # Handle output path
        output_file = None
        if isinstance(result, (tuple, list)) and len(result) > 0:
            output_file = result[0]
        elif isinstance(result, str):
            output_file = result

        if not output_file or not Path(output_file).exists():
            print("[ERROR] Inference finished but no output image file was returned by the Space.", file=sys.stderr)
            sys.exit(1)

        # Copy to destination output path
        shutil.copyfile(output_file, output_path)
        print(f"[3/3] Done! Try-on result successfully saved to: {output_path}")
        print("-" * 65)

    except Exception as exc:
        err_msg = str(exc)
        print("\n" + "=" * 65, file=sys.stderr)
        print("[ERROR] Hugging Face IDM-VTON inference failed.", file=sys.stderr)
        print("=" * 65, file=sys.stderr)

        err_lower = err_msg.lower()
        if "quota" in err_lower or "queue" in err_lower or "busy" in err_lower or "sleeping" in err_lower:
            print("Reason: The Hugging Face Space is currently busy, queued, or asleep.", file=sys.stderr)
            print("Suggestion: Please wait a couple of minutes and try again.", file=sys.stderr)
        elif "unauthorized" in err_lower or "401" in err_lower or "token" in err_lower:
            print("Reason: Invalid or expired Hugging Face token in backend/.env.", file=sys.stderr)
            print("Suggestion: Check that your HF_TOKEN has 'read' permissions at https://huggingface.co/settings/tokens", file=sys.stderr)
        else:
            print(f"Details: {err_msg}", file=sys.stderr)

        print("=" * 65 + "\n", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
