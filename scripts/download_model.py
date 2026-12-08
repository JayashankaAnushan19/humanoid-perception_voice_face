"""Download the offline Vosk speech model into models/ (skipped if it's already there)."""
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

MODEL_NAME = "vosk-model-small-en-us-0.15"
MODEL_URL = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"
MODELS_DIR = Path(__file__).resolve().parent.parent / "models"


def progress(blocks, block_size, total):
    if total > 0:
        done = min(blocks * block_size, total)
        bar = "#" * int(30 * done / total)
        print(f"\r  [{bar:<30}] {done / 1e6:5.1f} / {total / 1e6:.1f} MB", end="", flush=True)


def main():
    target = MODELS_DIR / MODEL_NAME
    if target.is_dir() and any(target.iterdir()):
        print(f"[ok] Speech model already downloaded: models/{MODEL_NAME}")
        return 0

    MODELS_DIR.mkdir(exist_ok=True)
    archive = MODELS_DIR / f"{MODEL_NAME}.zip.part"
    print(f"[setup] Downloading the speech model (about 40 MB) from {MODEL_URL}")
    try:
        urllib.request.urlretrieve(MODEL_URL, archive, progress)
        print()
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(MODELS_DIR)
    except Exception as exc:
        print(f"\n[error] Could not download the speech model: {exc}")
        print(f"        Download it yourself from {MODEL_URL}")
        print(f"        and unzip it so this folder exists: models/{MODEL_NAME}")
        if target.exists() and not any(target.iterdir()):
            shutil.rmtree(target, ignore_errors=True)
        return 1
    finally:
        archive.unlink(missing_ok=True)

    print(f"[ok] Speech model ready: models/{MODEL_NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
