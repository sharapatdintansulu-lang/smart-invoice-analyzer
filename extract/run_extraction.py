"""Batch-extract documents and save predictions for evaluation."""

import logging
import time
from pathlib import Path

from extract import extract

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS_DIR = PROJECT_ROOT / "data" / "documents"
PREDICTIONS_DIR = PROJECT_ROOT / "eval" / "predictions" / "llm"
SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg"}
API_DELAY_SECONDS = 5


def run_extraction() -> dict[str, int]:
    """Extract pending supported documents and report a completion summary."""
    PREDICTIONS_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(
        path
        for path in DOCUMENTS_DIR.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    saved = skipped = failed = api_calls = 0

    for index, file_path in enumerate(files, start=1):
        prediction_path = PREDICTIONS_DIR / f"{file_path.stem}.json"
        if prediction_path.exists():
            skipped += 1
            print(f"[{index}/{len(files)}] Skipped {file_path.name} (prediction exists)")
            continue

        print(f"[{index}/{len(files)}] Extracting {file_path.name}")
        if api_calls:
            time.sleep(API_DELAY_SECONDS)
        api_calls += 1
        try:
            document = extract(file_path)
            prediction_path.write_text(
                f"{document.model_dump_json(indent=2)}\n",
                encoding="utf-8",
            )
        except Exception as error:
            failed += 1
            logging.error(
                "Failed to extract %s (%s): %s",
                file_path.name,
                type(error).__name__,
                error,
            )
            continue

        saved += 1
        print(f"[{index}/{len(files)}] Saved {prediction_path.name}")

    summary = {"saved": saved, "skipped": skipped, "failed": failed}
    print(
        f"Summary: {len(files)} files; "
        f"{saved} saved, {skipped} skipped, {failed} failed."
    )
    return summary


if __name__ == "__main__":
    run_extraction()
