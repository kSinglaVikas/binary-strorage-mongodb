from __future__ import annotations

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient


def load_config() -> dict[str, str]:
    load_dotenv()

    mongodb_uri = os.getenv("MONGODB_URI")
    mongodb_db = os.getenv("MONGODB_DB")
    collection_binary = os.getenv("COLLECTION_BINARY", "col2")

    if not mongodb_uri:
        raise ValueError("Missing MONGODB_URI in .env")
    if not mongodb_db:
        raise ValueError("Missing MONGODB_DB in .env")

    return {
        "mongodb_uri": mongodb_uri,
        "mongodb_db": mongodb_db,
        "collection_binary": collection_binary,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Read a file back from Mongo binary collection.")
    parser.add_argument(
        "relative_path",
        help="relative_path used during ingest (example: MYFILE.pdf or subdir/MYFILE.pdf)",
    )
    parser.add_argument(
        "--out",
        default="./restored",
        help="Output directory or full output file path (default: ./restored)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_config()

    client = MongoClient(config["mongodb_uri"])
    db = client[config["mongodb_db"]]
    coll_binary = db[config["collection_binary"]]

    try:
        docs = list(
            coll_binary.find({"relative_path": args.relative_path}).sort("chunk_index", 1)
        )

        if not docs:
            print(f"No binary documents found for relative_path={args.relative_path}")
            return

        file_name = docs[0].get("file_name", Path(args.relative_path).name)
        output_arg = Path(args.out)

        if output_arg.suffix:
            output_file = output_arg
            output_file.parent.mkdir(parents=True, exist_ok=True)
        else:
            output_arg.mkdir(parents=True, exist_ok=True)
            output_file = output_arg / file_name

        raw_bytes = b"".join(bytes(doc["data"]) for doc in docs)
        output_file.write_bytes(raw_bytes)

        total_chunks = docs[0].get("total_chunks")
        if isinstance(total_chunks, int) and total_chunks != len(docs):
            print(
                f"Warning: expected {total_chunks} chunks but found {len(docs)} chunks for {args.relative_path}."
            )

        print(f"Restored {args.relative_path} -> {output_file.resolve()} ({len(raw_bytes)} bytes)")
    finally:
        client.close()


if __name__ == "__main__":
    main()
