from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Iterable

import config

logger = logging.getLogger(__name__)


def write_output_csv(records: list[dict], path: Path = config.OUTPUT_CSV) -> None:
    """Write all extracted records (both pipelines, all files) to output.csv."""
    if not records:
        logger.warning("No records to write to %s", path)
        return

    fieldnames = ["source_file", "pipeline"] + config.FIELDS
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)

    logger.info("Wrote %d rows → %s", len(records), path)


def write_comparison_csv(
    comparisons: list[dict], path: Path = config.COMPARISON_CSV
) -> None:
    """Write comparison_report.csv."""
    if not comparisons:
        logger.warning("No comparison data to write to %s", path)
        return

    fieldnames = list(comparisons[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(comparisons)

    logger.info("Wrote comparison report → %s", path)
