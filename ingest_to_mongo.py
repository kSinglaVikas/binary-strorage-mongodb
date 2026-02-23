from __future__ import annotations

import base64
import mimetypes
from datetime import datetime, timezone
from pathlib import Path

from bson.binary import Binary
from dotenv import load_dotenv
from gridfs import GridFSBucket
from pymongo import MongoClient
import os


CHUNK_SIZE_BYTES = 8 * 1024 * 1024


def load_config() -> dict[str, str]:
    load_dotenv()

    mongodb_uri = os.getenv("MONGODB_URI")
    mongodb_db = os.getenv("MONGODB_DB")
    data_dir = os.getenv("DATA_DIR", "./data")

    if not mongodb_uri:
        raise ValueError("Missing MONGODB_URI in .env")
    if not mongodb_db:
        raise ValueError("Missing MONGODB_DB in .env")

    return {
        "mongodb_uri": mongodb_uri,
        "mongodb_db": mongodb_db,
        "data_dir": data_dir,
        "collection_base64": os.getenv("COLLECTION_BASE64", "coll1"),
        "collection_binary": os.getenv("COLLECTION_BINARY", "col2"),
        "gridfs_bucket": os.getenv("GRIDFS_BUCKET", "col3"),
    }


def get_files(data_dir: str) -> list[Path]:
    root = Path(data_dir)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Data directory not found: {root}")

    return [p for p in root.rglob("*") if p.is_file()]


def chunk_bytes(data: bytes, chunk_size: int) -> list[bytes]:
    return [data[i : i + chunk_size] for i in range(0, len(data), chunk_size)]


def get_storage_size(db, collection_name: str) -> int:
    try:
        stats = db.command("collStats", collection_name)
        return int(stats.get("storageSize", 0))
    except Exception:
        return 0


def print_progress(current: int, total: int, bar_width: int = 40) -> None:
    if total <= 0:
        return

    progress_ratio = current / total
    completed = int(bar_width * progress_ratio)
    bar = "#" * completed + "-" * (bar_width - completed)
    percent = progress_ratio * 100
    print(f"\rProgress: [{bar}] {percent:6.2f}% ({current}/{total})", end="", flush=True)


def main() -> None:
    config = load_config()
    files = get_files(config["data_dir"])
    total_files = len(files)

    if not files:
        print("No files found in data folder.")
        return

    client = MongoClient(config["mongodb_uri"])
    db = client[config["mongodb_db"]]

    coll_base64 = db[config["collection_base64"]]
    coll_binary = db[config["collection_binary"]]
    gridfs_bucket = GridFSBucket(db, bucket_name=config["gridfs_bucket"])

    inserted = 0
    try:
        print_progress(0, total_files)
        for file_path in files:
            raw_bytes = file_path.read_bytes()
            mime_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
            relative_path = str(file_path.relative_to(Path(config["data_dir"])))

            metadata = {
                "file_name": file_path.name,
                "relative_path": relative_path,
                "size": len(raw_bytes),
                "content_type": mime_type,
                "ingested_at": datetime.now(timezone.utc),
            }

            chunks = chunk_bytes(raw_bytes, CHUNK_SIZE_BYTES)
            total_chunks = len(chunks)

            coll_base64.delete_many({"relative_path": relative_path})
            coll_binary.delete_many({"relative_path": relative_path})

            for chunk_index, chunk in enumerate(chunks):
                coll_base64.insert_one(
                    {
                        **metadata,
                        "chunk_index": chunk_index,
                        "total_chunks": total_chunks,
                        "data": base64.b64encode(chunk).decode("utf-8"),
                    }
                )

                coll_binary.insert_one(
                    {
                        **metadata,
                        "chunk_index": chunk_index,
                        "total_chunks": total_chunks,
                        "data": Binary(chunk),
                    }
                )

            gridfs_bucket.upload_from_stream(
                file_path.name,
                raw_bytes,
                metadata=metadata,
            )

            inserted += 1
            print_progress(inserted, total_files)

        print()

        print(
            f"Done. Processed {inserted} files into collections "
            f"{config['collection_base64']}, {config['collection_binary']} and GridFS bucket {config['gridfs_bucket']}."
        )

        base64_storage = get_storage_size(db, config["collection_base64"])
        binary_storage = get_storage_size(db, config["collection_binary"])
        gridfs_chunks_storage = get_storage_size(db, f"{config['gridfs_bucket']}.chunks")
        gridfs_files_storage = get_storage_size(db, f"{config['gridfs_bucket']}.files")

        if base64_storage > 0:
            metric_binary_vs_base64 = 1 - (binary_storage / base64_storage)
            metric_gridfs_vs_base64 = 1 - (
                (gridfs_chunks_storage + gridfs_files_storage) / base64_storage
            )
            binary_ratio_pct = (binary_storage / base64_storage) * 100
            gridfs_ratio_pct = (
                ((gridfs_chunks_storage + gridfs_files_storage) / base64_storage) * 100
            )

            print(f"1 - (binary_storage/base64_storage) = {metric_binary_vs_base64:.6f}")
            print(f"binary_storage/base64_storage = {binary_ratio_pct:.2f}%")
            print(
                "1 - ((gridfs_chunks_storage + gridfs_files_storage)/base64_storage) "
                f"= {metric_gridfs_vs_base64:.6f}"
            )
            print(
                "(gridfs_chunks_storage + gridfs_files_storage)/base64_storage "
                f"= {gridfs_ratio_pct:.2f}%"
            )
            print(
                f"storageSize bytes -> base64: {base64_storage}, binary: {binary_storage}, "
                f"gridfs.files: {gridfs_files_storage}, gridfs.chunks: {gridfs_chunks_storage}"
            )
        else:
            print("Skipped ratio metrics because base64 collection storageSize is 0.")
    finally:
        client.close()


if __name__ == "__main__":
    main()
