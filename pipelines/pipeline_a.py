
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import requests
from openai import AzureOpenAI

import config

logger = logging.getLogger(__name__)

# Prompt template 
_SYSTEM_PROMPT = """\
You are an expert invoice parser. The user will supply raw OCR text extracted
from an invoice image.  Return ONLY a valid JSON object - no markdown fences,
no extra keys - with exactly these keys:

  invoice_number   (string)
  invoice_date     (string, ISO-8601 preferred, e.g. "2015-09-09")
  seller_name      (string)
  seller_tax_id    (string)
  client_name      (string)
  client_tax_id    (string)
  net_worth        (string, numeric value as text)
  vat              (string, numeric value as text)
  gross_worth      (string, numeric value as text)

Use null for any field you cannot find. Do not invent values.
"""

# OCR

def _ocr_read_api(image_path: Path) -> str:
    """Call Azure Computer Vision Read API and return the extracted text."""
    endpoint = config.CV_ENDPOINT
    key = config.CV_KEY

    submit_url = f"{endpoint}/vision/v3.2/read/analyze"
    headers = {"Ocp-Apim-Subscription-Key": key}

    with open(image_path, "rb") as f:
        image_bytes = f.read()

    content_type = (
        "image/jpeg" if image_path.suffix.lower() in (".jpg", ".jpeg")
        else "image/png" if image_path.suffix.lower() == ".png"
        else "application/octet-stream"
    )

    response = requests.post(
        submit_url,
        headers={**headers, "Content-Type": content_type},
        data=image_bytes,
        timeout=30,
    )
    response.raise_for_status()

    # Poll for result
    operation_url = response.headers["Operation-Location"]
    for attempt in range(30):
        time.sleep(2)
        result_resp = requests.get(
            operation_url,
            headers={"Ocp-Apim-Subscription-Key": key},
            timeout=15,
        )
        result_resp.raise_for_status()
        result = result_resp.json()

        status = result.get("status", "")
        if status == "succeeded":
            break
        if status == "failed":
            raise RuntimeError(f"OCR job failed for {image_path.name}")
    else:
        raise TimeoutError(f"OCR polling timed out for {image_path.name}")

    # Collecting text 
    lines: list[str] = []
    for page in result.get("analyzeResult", {}).get("readResults", []):
        for line in page.get("lines", []):
            lines.append(line["text"])

    return "\n".join(lines)


def _extract_with_llm(ocr_text: str) -> dict[str, str | None]:
    """Send OCR text to Azure OpenAI and get structured invoice fields."""
    client = AzureOpenAI(
        azure_endpoint=config.OPENAI_ENDPOINT,
        api_key=config.OPENAI_KEY,
        api_version=config.OPENAI_API_VERSION,
    )

    response = client.chat.completions.create(
        model=config.OPENAI_DEPLOYMENT,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"OCR TEXT:\n\n{ocr_text}"},
        ],
        temperature=0,
        max_tokens=512,
    )

    raw = response.choices[0].message.content.strip()

    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.error("LLM returned non-JSON response:\n%s", raw)
        raise ValueError("LLM did not return valid JSON") from exc

    return {field: str(data.get(field) or "") for field in config.FIELDS}


# Public entry-point 

def extract(image_path: Path) -> dict[str, str]:
    logger.info("[Pipeline A] OCR → LLM  |  %s", image_path.name)

    ocr_text = _ocr_read_api(image_path)
    logger.debug("[Pipeline A] OCR text (%d chars)", len(ocr_text))

    fields = _extract_with_llm(ocr_text)
    fields["source_file"] = image_path.name
    fields["pipeline"] = "A_OCR_LLM"
    return fields
