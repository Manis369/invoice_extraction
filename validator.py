
from __future__ import annotations

import re
import logging
from typing import Optional

import config

logger = logging.getLogger(__name__)

def _normalise(value: str | None) -> str:
    """Lower-case, remove punctuation/whitespace for fuzzy comparison."""
    if not value:
        return ""
    cleaned = re.sub(r"[$€£\s,\.]", "", str(value).lower().strip())
    return cleaned


def _values_match(a: str | None, b: str | None) -> bool:
    """Return True when both values normalise to the same string.
    Numeric values are compared as floats to handle trailing-zero differences
    (e.g. '1612.50' vs '1612.5').
    ERROR values are never considered a match.
    """
    na, nb = _normalise(a), _normalise(b)
   
    if na == "error" or nb == "error":
        return False
    if na == nb:
        return True

    def _to_float(s: str | None) -> float | None:
        if not s:
            return None
        cleaned = re.sub(r"[$€£\s,]", "", str(s).strip())
        try:
            return float(cleaned)
        except ValueError:
            return None

    fa, fb = _to_float(a), _to_float(b)
    if fa is not None and fb is not None:
        return fa == fb
    return False

def compare(
    results_a: list[dict],
    results_b: list[dict],
) -> list[dict]:

    a_map: dict[str, dict] = {r["source_file"]: r for r in results_a}
    b_map: dict[str, dict] = {r["source_file"]: r for r in results_b}

    all_files = sorted(set(a_map) | set(b_map))
    rows: list[dict] = []

    total_fields = 0
    matched_fields = 0

    for filename in all_files:
        rec_a = a_map.get(filename, {})
        rec_b = b_map.get(filename, {})

        for field in config.FIELDS:
            val_a = rec_a.get(field, "")
            val_b = rec_b.get(field, "")
            is_match = _values_match(val_a, val_b)
            confidence = "HIGH" if is_match else "LOW"

            rows.append(
                {
                    "source_file":       filename,
                    "field":             field,
                    "pipeline_a_value":  val_a,
                    "pipeline_b_value":  val_b,
                    "match":             str(is_match),
                    "confidence_flag":   confidence,
                }
            )

            total_fields += 1
            if is_match:
                matched_fields += 1

    if total_fields:
        agreement_pct = round(100 * matched_fields / total_fields, 1)
    else:
        agreement_pct = 0.0

    rows.append(
        {
            "source_file":       "=== SUMMARY ===",
            "field":             "ALL FIELDS",
            "pipeline_a_value":  f"files processed: {len(all_files)}",
            "pipeline_b_value":  f"fields compared: {total_fields}",
            "match":             f"matched: {matched_fields}",
            "confidence_flag":   f"agreement: {agreement_pct}%",
        }
    )

    logger.info(
        "Comparison complete – %d files, %d fields, %.1f%% agreement",
        len(all_files),
        total_fields,
        agreement_pct,
    )
    return rows
