"""Fetch the public Instacart mirror and prepare the reproducible input subset.

The prior-items CSV uploaded for GrocerIQ contains 1,048,561 data rows. For a
reproducible cloud build this script streams the first same number of rows from
the public Hugging Face mirror, then downloads the other five CSVs unchanged.
It never creates or fabricates transaction rows.
"""
from __future__ import annotations

import argparse
import shutil
import time
from pathlib import Path
from urllib.request import Request, urlopen

BASE_URL = "https://huggingface.co/datasets/attik/Instacart-Market-Basket-Analysis/resolve/main/"
RAW = Path(__file__).resolve().parent / "data" / "raw"
FILES = [
    "orders.csv",
    "order_products__train.csv",
    "products.csv",
    "aisles.csv",
    "departments.csv",
]


def open_url(url: str):
    request = Request(url, headers={"User-Agent": "GrocerIQ-reproducible-build/1.0"})
    return urlopen(request, timeout=120)


def download_file(name: str, base_url: str, retries: int = 3) -> Path:
    destination = RAW / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    url = base_url.rstrip("/") + "/" + name + "?download=true"
    for attempt in range(1, retries + 1):
        temp = destination.with_suffix(destination.suffix + ".part")
        try:
            print(f"Downloading {name} (attempt {attempt}/{retries})", flush=True)
            with open_url(url) as response, temp.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            if temp.stat().st_size == 0:
                raise RuntimeError(f"Downloaded empty file: {name}")
            temp.replace(destination)
            print(f"Downloaded {name}: {destination.stat().st_size:,} bytes", flush=True)
            return destination
        except Exception:
            temp.unlink(missing_ok=True)
            if attempt == retries:
                raise
            time.sleep(attempt * 2)
    raise RuntimeError(f"Unable to download {name}")


def download_prior_prefix(max_rows: int, base_url: str, retries: int = 3) -> Path:
    if max_rows < 1:
        raise ValueError("max_rows must be positive")
    destination = RAW / "order_products__prior.csv"
    destination.parent.mkdir(parents=True, exist_ok=True)
    url = base_url.rstrip("/") + "/order_products__prior.csv?download=true"
    for attempt in range(1, retries + 1):
        temp = destination.with_suffix(destination.suffix + ".part")
        try:
            print(f"Streaming first {max_rows:,} prior item rows (attempt {attempt}/{retries})", flush=True)
            written_rows = 0
            with open_url(url) as response, temp.open("wb") as output:
                header = response.readline()
                if not header:
                    raise RuntimeError("Prior-item source returned an empty response")
                output.write(header)
                for _ in range(max_rows):
                    line = response.readline()
                    if not line:
                        break
                    output.write(line)
                    written_rows += 1
            if written_rows != max_rows:
                raise RuntimeError(f"Expected {max_rows:,} prior rows but received {written_rows:,}")
            temp.replace(destination)
            print(f"Prepared prior CSV: {written_rows:,} rows, {destination.stat().st_size:,} bytes", flush=True)
            return destination
        except Exception:
            temp.unlink(missing_ok=True)
            if attempt == retries:
                raise
            time.sleep(attempt * 2)
    raise RuntimeError("Unable to stream prior-item data")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-prior-rows", type=int, default=1_048_561)
    parser.add_argument("--base-url", default=BASE_URL, help=argparse.SUPPRESS)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        target = RAW / name
        if args.force or not target.exists():
            download_file(name, args.base_url)
        else:
            print(f"Using existing {name}: {target.stat().st_size:,} bytes", flush=True)
    prior = RAW / "order_products__prior.csv"
    if args.force or not prior.exists():
        download_prior_prefix(args.max_prior_rows, args.base_url)
    else:
        print(f"Using existing prior CSV: {prior.stat().st_size:,} bytes", flush=True)
    print("All six raw CSV inputs are ready.", flush=True)


if __name__ == "__main__":
    main()
