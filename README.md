# Binary Storage Demo (MongoDB)

This project downloads PDF files, stores them in MongoDB using 3 approaches, and reads files back from binary chunks.

## What this project does

- `coll1` (`COLLECTION_BASE64`): stores file content as Base64 (chunked for large files)
- `col2` (`COLLECTION_BINARY`): stores file content as BSON Binary (chunked for large files)
- `col3` (`GRIDFS_BUCKET`): stores full files in GridFS (`<bucket>.files` + `<bucket>.chunks`)

## Files

- `download_pdfs.py` - downloads PDFs from Kaggle dataset and copies them to `data/`
- `ingest_to_mongo.py` - ingests files from `data/` into all 3 Mongo storage patterns
- `read_binary_file.py` - reconstructs a file from binary collection chunks
- `.env.example` - configuration template

## Setup

1. Create and activate virtual environment (if not already active)
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Create `.env` (or copy from `.env.example`) with values like:

```env
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=binary_storage
DATA_DIR=./data
COLLECTION_BASE64=base64_data
COLLECTION_BINARY=binary_data
GRIDFS_BUCKET=binary_files
```

## Download PDFs from Kaggle

```bash
python download_pdfs.py
```

This downloads dataset `manisha717/dataset-of-pdf-files` and copies all `.pdf` files into `data/`.

## Ingest into MongoDB

```bash
python ingest_to_mongo.py
```

Output includes:
- Progress bar in `%` while ingesting
- Storage comparison metrics at end:
  - `1 - (binary_storage/base64_storage)`
  - `1 - ((gridfs_chunks_storage + gridfs_files_storage)/base64_storage)`
  - Ratio percentages and raw `storageSize` bytes

## Read back from binary collection

Use the `relative_path` used at ingest time (for your current data this is usually the PDF filename in `data/`).

```bash
python read_binary_file.py "MYFILE.pdf"
```

Optional output path:

```bash
python read_binary_file.py "MYFILE.pdf" --out ./restored
python read_binary_file.py "MYFILE.pdf" --out ./restored/custom_name.pdf
```

## Notes

- MongoDB document size limit is ~16MB. For `coll1` and `col2`, this project stores large files in chunks.
- GridFS is naturally suited for large files and stores metadata separately from chunks.
