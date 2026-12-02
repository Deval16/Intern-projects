"""Build the compact SQLite inference store from trained recommender artifacts."""
from __future__ import annotations

import csv
import json
import os
import sqlite3
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ART = HERE / "artifacts"
DB = ART / "artifact_store.sqlite3"


def load_json(name: str):
    with (ART / name).open("r", encoding="utf-8") as f:
        return json.load(f)


def rows_for_json_mapping(name: str, transform, batch_size: int = 50_000):
    mapping = load_json(name)
    rows = []
    for source, values in mapping.items():
        for value in values:
            rows.append(transform(source, value))
            if len(rows) >= batch_size:
                yield rows
                rows = []
    if rows:
        yield rows
    del mapping


def main():
    required = [
        "metadata.json", "product_catalog.json", "popular.json", "user_history.json",
        "association_rules.json", "cf_neighbors.json", "content_neighbors.json",
        "model_evaluation.csv", "department_purchase_counts.csv",
    ]
    bundle = HERE / "artifact_bundle.zip"
    missing = [name for name in required if not (ART / name).is_file()]
    if missing and bundle.is_file():
        with zipfile.ZipFile(bundle) as archive:
            for member in archive.infolist():
                if Path(member.filename).name == member.filename and member.filename in required:
                    archive.extract(member, ART)
        missing = [name for name in required if not (ART / name).is_file()]
    if missing:
        raise FileNotFoundError(
            "Missing model artifacts: " + ", ".join(missing)
            + ". Run train.py first, or place artifact_bundle.zip next to this script."
        )

    ART.mkdir(parents=True, exist_ok=True)
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    try:
        con.executescript("""
        PRAGMA journal_mode=OFF;
        PRAGMA synchronous=OFF;
        PRAGMA temp_store=MEMORY;
        PRAGMA page_size=4096;

        CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE products (
          product_id INTEGER PRIMARY KEY, product_name TEXT NOT NULL,
          aisle_id INTEGER, aisle TEXT, department_id INTEGER, department TEXT,
          purchase_count INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX idx_products_name ON products(product_name);
        CREATE INDEX idx_products_department ON products(department);

        CREATE TABLE popularity (
          rank INTEGER PRIMARY KEY, product_id INTEGER NOT NULL UNIQUE,
          purchase_count INTEGER NOT NULL
        );

        CREATE TABLE user_history (
          user_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
          purchase_count INTEGER NOT NULL, last_order_number INTEGER NOT NULL,
          PRIMARY KEY(user_id, product_id)
        );
        CREATE INDEX idx_user_history_user_order
          ON user_history(user_id, last_order_number DESC, purchase_count DESC);

        CREATE TABLE association_rules (
          source_product INTEGER NOT NULL, target_product INTEGER NOT NULL,
          confidence REAL NOT NULL, lift REAL NOT NULL, support REAL NOT NULL,
          pair_count INTEGER NOT NULL, PRIMARY KEY(source_product, target_product)
        );
        CREATE INDEX idx_assoc_source ON association_rules(source_product, lift DESC, confidence DESC);

        CREATE TABLE cf_neighbors (
          source_product INTEGER NOT NULL, target_product INTEGER NOT NULL,
          similarity REAL NOT NULL, PRIMARY KEY(source_product, target_product)
        );
        CREATE INDEX idx_cf_source ON cf_neighbors(source_product, similarity DESC);

        CREATE TABLE content_neighbors (
          source_product INTEGER NOT NULL, target_product INTEGER NOT NULL,
          similarity REAL NOT NULL, PRIMARY KEY(source_product, target_product)
        );
        CREATE INDEX idx_content_source ON content_neighbors(source_product, similarity DESC);

        CREATE TABLE model_evaluation (model TEXT PRIMARY KEY, metrics_json TEXT NOT NULL);
        CREATE TABLE department_counts (department TEXT PRIMARY KEY, purchase_lines INTEGER NOT NULL);
        """)

        metadata = load_json("metadata.json")
        con.executemany(
            "INSERT INTO metadata(key,value) VALUES(?,?)",
            [(key, json.dumps(value)) for key, value in metadata.items()],
        )

        catalog = load_json("product_catalog.json")
        product_rows = []
        for key, item in catalog.items():
            product_rows.append((
                int(key), str(item.get("product_name", "Unknown product")),
                int(item.get("aisle_id") or 0), str(item.get("aisle") or "unknown aisle"),
                int(item.get("department_id") or 0), str(item.get("department") or "unknown department"),
                int(item.get("purchase_count") or 0),
            ))
        con.executemany("INSERT INTO products VALUES(?,?,?,?,?,?,?)", product_rows)
        del catalog, product_rows

        popular = load_json("popular.json")
        con.executemany(
            "INSERT INTO popularity(rank,product_id,purchase_count) VALUES(?,?,?)",
            [(rank, int(pid), int(count)) for rank, (pid, count) in enumerate(popular, start=1)],
        )
        del popular

        histories = load_json("user_history.json")
        history_rows = []
        for user_id, history in histories.items():
            for product_id, count, last_order in history:
                history_rows.append((int(user_id), int(product_id), int(count), int(last_order)))
                if len(history_rows) >= 50_000:
                    con.executemany("INSERT INTO user_history VALUES(?,?,?,?)", history_rows)
                    history_rows.clear()
        if history_rows:
            con.executemany("INSERT INTO user_history VALUES(?,?,?,?)", history_rows)
        del histories, history_rows

        assoc_transform = lambda src, x: (
            int(src), int(x[0]), float(x[1]), float(x[2]), float(x[3]), int(x[4])
        )
        cf_transform = lambda src, x: (int(src), int(x[0]), float(x[1]))
        content_transform = lambda src, x: (int(src), int(x[0]), float(x[1]))

        for name, table, transform in [
            ("association_rules.json", "association_rules", assoc_transform),
            ("cf_neighbors.json", "cf_neighbors", cf_transform),
            ("content_neighbors.json", "content_neighbors", content_transform),
        ]:
            for batch in rows_for_json_mapping(name, transform):
                placeholders = ",".join(["?"] * len(batch[0]))
                con.executemany(f"INSERT INTO {table} VALUES({placeholders})", batch)

        with (ART / "model_evaluation.csv").open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                model = row.pop("model")
                clean = {}
                for key, value in row.items():
                    if value == "":
                        clean[key] = None
                    elif value.lower() in ("true", "false"):
                        clean[key] = value.lower() == "true"
                    else:
                        try:
                            clean[key] = int(value) if str(int(float(value))) == value else float(value)
                        except ValueError:
                            clean[key] = value
                con.execute(
                    "INSERT INTO model_evaluation(model,metrics_json) VALUES(?,?)",
                    (model, json.dumps(clean)),
                )

        with (ART / "department_purchase_counts.csv").open(newline="", encoding="utf-8") as f:
            for row in csv.reader(f):
                if len(row) >= 2:
                    try:
                        con.execute(
                            "INSERT OR REPLACE INTO department_counts(department,purchase_lines) VALUES(?,?)",
                            (row[0], int(row[1])),
                        )
                    except ValueError:
                        pass

        con.commit()
        con.execute("VACUUM")
    finally:
        con.close()

    print(f"Built {DB} ({DB.stat().st_size:,} bytes)", flush=True)
    if os.getenv("COMPRESS_ARTIFACT_STORE", "0") == "1":
        import gzip
        gz = ART / "artifact_store.sqlite3.gz"
        with DB.open("rb") as source, gz.open("wb") as raw:
            with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=6, mtime=0) as output:
                while chunk := source.read(1024 * 1024):
                    output.write(chunk)
        print(f"Compressed store: {gz} ({gz.stat().st_size:,} bytes)", flush=True)


if __name__ == "__main__":
    main()
