"""Generate one printable QR code for every museum item that has a QR location.

Final QR payload contract:
    {base_url}/visit?item={item_id}

Examples:
    python generate_qr.py --base-url http://localhost:5173
    python generate_qr.py --base-url https://your-final-domain.example

Do not print the final set until the permanent HTTPS deployment URL is known.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urlunsplit

import qrcode
from qrcode.constants import ERROR_CORRECT_Q

ITEM_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")
TRUE_VALUES = {"1", "true", "yes", "y"}


def parse_args() -> argparse.Namespace:
    script_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default=os.getenv("QR_BASE_URL", "http://localhost:5173"),
        help="Frontend origin used in QR URLs. Default: %(default)s",
    )
    parser.add_argument(
        "--nodes-csv",
        type=Path,
        help="Optional map_nodes.csv. Only rows with has_qr=true and item_id are used.",
    )
    parser.add_argument(
        "--item-ids",
        type=Path,
        default=script_dir / "item_ids.txt",
        help="Fallback newline-delimited item IDs. Default: %(default)s",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=script_dir / "generated",
        help="Directory for PNG files and manifest.csv. Default: %(default)s",
    )
    parser.add_argument(
        "--box-size",
        type=int,
        default=12,
        help="QR module pixel size. Default: %(default)s",
    )
    return parser.parse_args()


def clean_base_url(value: str) -> str:
    value = value.strip().rstrip("/")
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("--base-url must be a complete http:// or https:// URL.")
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", ""))


def load_item_ids_from_csv(path: Path) -> list[str]:
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required = {"item_id", "has_qr"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"{path} must contain columns: {sorted(required)}")

        item_ids = []
        for row in reader:
            item_id = (row.get("item_id") or "").strip()
            has_qr = (row.get("has_qr") or "").strip().lower() in TRUE_VALUES
            if item_id and has_qr:
                item_ids.append(item_id)
    return item_ids


def load_item_ids_from_text(path: Path) -> list[str]:
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def validate_item_ids(item_ids: list[str]) -> list[str]:
    unique = sorted(set(item_ids))
    invalid = [item_id for item_id in unique if not ITEM_ID_PATTERN.fullmatch(item_id)]
    if invalid:
        raise ValueError(f"Invalid item IDs: {invalid}")
    if not unique:
        raise ValueError("No QR item IDs were found.")
    return unique


def make_item_url(base_url: str, item_id: str) -> str:
    return f"{base_url}/visit?{urlencode({'item': item_id})}"


def generate_qr(url: str, destination: Path, box_size: int) -> None:
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_Q,
        box_size=box_size,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    image.save(destination)


def main() -> None:
    args = parse_args()
    base_url = clean_base_url(args.base_url)

    if args.nodes_csv:
        item_ids = load_item_ids_from_csv(args.nodes_csv)
        source = args.nodes_csv
    else:
        item_ids = load_item_ids_from_text(args.item_ids)
        source = args.item_ids

    item_ids = validate_item_ids(item_ids)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = args.output_dir / "manifest.csv"
    with manifest_path.open("w", encoding="utf-8", newline="") as manifest:
        writer = csv.DictWriter(manifest, fieldnames=["item_id", "filename", "url"])
        writer.writeheader()

        for item_id in item_ids:
            filename = f"{item_id}.png"
            url = make_item_url(base_url, item_id)
            generate_qr(url, args.output_dir / filename, args.box_size)
            writer.writerow({"item_id": item_id, "filename": filename, "url": url})
            print(f"[OK] {filename} -> {url}")

    print()
    print(f"Source: {source}")
    print(f"Generated QR codes: {len(item_ids)}")
    print(f"Output: {args.output_dir.resolve()}")
    print(f"Manifest: {manifest_path.resolve()}")


if __name__ == "__main__":
    main()
