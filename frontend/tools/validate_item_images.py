"""Validate the 31 local item images before frontend delivery."""

from pathlib import Path
from PIL import Image

EXPECTED_IDS = {
    line.strip()
    for line in (Path(__file__).resolve().parents[2] / "qr_codes" / "item_ids.txt")
    .read_text(encoding="utf-8")
    .splitlines()
    if line.strip()
}

IMAGE_DIR = Path(__file__).resolve().parents[1] / "public" / "item_images"
images = {path.stem: path for path in IMAGE_DIR.glob("*.webp")}

missing = sorted(EXPECTED_IDS - images.keys())
extra = sorted(images.keys() - EXPECTED_IDS)
wrong_size = []

for item_id, path in sorted(images.items()):
    with Image.open(path) as image:
        if image.size != (1200, 900):
            wrong_size.append((path.name, image.size))

print(f"Expected: {len(EXPECTED_IDS)}")
print(f"Found: {len(images)}")
print(f"Missing: {missing or 'none'}")
print(f"Extra: {extra or 'none'}")
print(f"Wrong size: {wrong_size or 'none'}")

if missing or extra or wrong_size:
    raise SystemExit(1)
