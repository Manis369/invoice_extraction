from __future__ import annotations

import argparse
import logging
import sys
import traceback
from pathlib import Path

import config
from pipelines import pipeline_a, pipeline_b
from utils.csv_utils import write_output_csv, write_comparison_csv
from utils.image_utils import collect_invoice_files
from validator import compare

# Logging 
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s – %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("main")


# Argument parsing 

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Invoice field extraction – Pipeline A (OCR+LLM) vs Pipeline B (Form Recognizer)"
    )
    parser.add_argument(
        "--file", "-f",
        type=Path,
        default=None,
        help="Path to a single invoice image (default: all files in invoices/)",
    )
    parser.add_argument(
        "--pipeline", "-p",
        choices=["a", "b", "both"],
        default="both",
        help="Which pipeline to run (default: both)",
    )
    parser.add_argument(
        "--invoices-dir", "-d",
        type=Path,
        default=config.INVOICES_DIR,
        help="Directory containing invoice images (default: invoices/)",
    )
    return parser.parse_args()


def _safe_extract(pipeline_fn, image_path: Path) -> dict | None:
    """Run a pipeline function and gracefully catch errors."""
    try:
        return pipeline_fn(image_path)
    except Exception:  
        logger.error(
            "Error in %s for %s:\n%s",
            pipeline_fn.__module__,
            image_path.name,
            traceback.format_exc(),
        )
        # Return an empty record so we can still compare the other pipeline
        return {
            "source_file": image_path.name,
            "pipeline": pipeline_fn.__module__,
            **{f: "ERROR" for f in config.FIELDS},
        }

def main() -> int:
    args = parse_args()

    # Collect files
    if args.file:
        if not args.file.exists():
            logger.error("File not found: %s", args.file)
            return 1
        image_files = [args.file]
    else:
        image_files = collect_invoice_files(args.invoices_dir)
        if not image_files:
            logger.error(
                "No supported invoice images found in '%s'.\n"
                "Supported extensions: jpg, jpeg, png, bmp, tiff, pdf",
                args.invoices_dir,
            )
            return 1

    logger.info("Found %d invoice file(s) to process.", len(image_files))

    results_a: list[dict] = []
    results_b: list[dict] = []

    for img in image_files:
        logger.info("─" * 60)
        logger.info("Processing: %s", img.name)

        if args.pipeline in ("a", "both"):
            rec = _safe_extract(pipeline_a.extract, img)
            if rec:
                results_a.append(rec)
                logger.info(
                    "[A] invoice_number=%s  seller=%s",
                    rec.get("invoice_number"), rec.get("seller_name"),
                )

        if args.pipeline in ("b", "both"):
            rec = _safe_extract(pipeline_b.extract, img)
            if rec:
                results_b.append(rec)
                logger.info(
                    "[B] invoice_number=%s  seller=%s",
                    rec.get("invoice_number"), rec.get("seller_name"),
                )

    all_records = results_a + results_b
    write_output_csv(all_records)

    # Write comparison_report.csv
    if args.pipeline == "both" and results_a and results_b:
        comparison_rows = compare(results_a, results_b)
        write_comparison_csv(comparison_rows)
    else:
        logger.info(
            "Skipping comparison report "
            "(need both pipelines to run with results)."
        )

    logger.info("─" * 60)
    logger.info("Done.")
    logger.info("  output.csv          →  %s", config.OUTPUT_CSV)
    logger.info("  comparison_report.csv →  %s", config.COMPARISON_CSV)
    return 0


if __name__ == "__main__":
    sys.exit(main())
