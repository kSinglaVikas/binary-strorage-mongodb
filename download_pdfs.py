from __future__ import annotations

import shutil
from pathlib import Path

import kagglehub


def main() -> None:
    data_dir = Path("data")
    data_dir.mkdir(parents=True, exist_ok=True)

    path = kagglehub.dataset_download("manisha717/dataset-of-pdf-files")
    dataset_path = Path(path)
    print("Path to dataset files:", dataset_path)

    pdf_files = [p for p in dataset_path.rglob("*.pdf") if p.is_file()]
    if not pdf_files:
        print("No PDF files found in downloaded dataset.")
        return

    copied = 0
    for src in pdf_files:
        destination = data_dir / src.name
        if destination.exists():
            destination = data_dir / f"{src.stem}_{copied}{src.suffix}"

        shutil.copy2(src, destination)
        copied += 1

    print(f"Copied {copied} PDF files to {data_dir.resolve()}")


if __name__ == "__main__":
    main()
