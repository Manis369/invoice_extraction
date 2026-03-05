from __future__ import annotations

import logging
import re
from pathlib import Path

from azure.ai.formrecognizer import DocumentAnalysisClient
from azure.core.credentials import AzureKeyCredential

import config

logger = logging.getLogger(__name__)

#  Mapping of fields  
_SDK_TO_CANONICAL: dict[str, str] = {
    "VendorName":         "seller_name",
    "VendorTaxId":        "seller_tax_id",
    "CustomerName":       "client_name",
    "CustomerTaxId":      "client_tax_id",
    "InvoiceId":          "invoice_number",
    "InvoiceDate":        "invoice_date",
    "SubTotal":           "net_worth",
    "TotalTax":           "vat",
    "InvoiceTotal":       "gross_worth",
}

# Regex pattern
_REGEX_RULES: dict[str, re.Pattern] = {
    "invoice_number": re.compile(
        r"invoice\s*(?:no|number|#)[:\s]*([A-Z0-9\-/]+)", re.I
    ),
    "invoice_date": re.compile(
        r"date\s*(?:of\s*issue)?[:\s]*([\d]{1,2}[\/\-.][\d]{1,2}[\/\-.][\d]{2,4})",
        re.I,
    ),
    "seller_name": re.compile(
        r"seller[:\s]+([\w\s,\.]+?)(?:\n|tax\s*id|iban)", re.I
    ),
    "seller_tax_id": re.compile(
        r"(?:seller.*?tax\s*id|tax\s*id)[:\s]*([\d\-]+)", re.I
    ),
    "client_name": re.compile(
        r"client[:\s]+([\w\s,\.]+?)(?:\n|tax\s*id)", re.I
    ),
    "client_tax_id": re.compile(
        r"(?:client.*?tax\s*id)[:\s]*([\d\-]+)", re.I
    ),
    "net_worth": re.compile(
        r"net\s*worth[^\d]*([\d\s,\.]+)", re.I
    ),
    "vat": re.compile(
        r"\bvat\b[^\d]*([\d\s,\.]+)", re.I
    ),
    "gross_worth": re.compile(
        r"gross\s*worth[^\d]*([\d\s,\.]+)", re.I
    ),
}


def _value_to_str(value) -> str:
    """Convert an SDK DocumentField value to a plain string."""
    if value is None:
        return ""
    vtype = value.value_type if hasattr(value, "value_type") else None
    if vtype == "currency":
        v = value.value
        if v is not None:
            return str(v.amount) if hasattr(v, "amount") else str(v)
    if vtype == "date":
        v = value.value
        return str(v) if v else ""
    # default: use content or string repr
    if hasattr(value, "content") and value.content:
        return value.content
    return str(value.value) if value.value else ""


# Regex
def _apply_regex_fallback(fields: dict[str, str], raw_text: str) -> dict[str, str]:
    """Fill empty fields using regex applied to the document's raw text."""
    for field_name, pattern in _REGEX_RULES.items():
        if not fields.get(field_name):
            m = pattern.search(raw_text)
            if m:
                fields[field_name] = m.group(1).strip()
    return fields


# Main
def extract(image_path: Path) -> dict[str, str]:

    logger.info("[Pipeline B] Form Recognizer prebuilt-invoice  |  %s", image_path.name)

    client = DocumentAnalysisClient(
        endpoint=config.FORM_RECOGNIZER_ENDPOINT,
        credential=AzureKeyCredential(config.FORM_RECOGNIZER_KEY),
    )

    with open(image_path, "rb") as f:
        poller = client.begin_analyze_document("prebuilt-invoice", document=f)

    result = poller.result()

    fields: dict[str, str] = {f: "" for f in config.FIELDS}

    if result.documents:
        doc = result.documents[0]
        sdk_fields = doc.fields or {}
        for sdk_name, canonical in _SDK_TO_CANONICAL.items():
            doc_field = sdk_fields.get(sdk_name)
            if doc_field:
                fields[canonical] = _value_to_str(doc_field)

    # Collect raw text 
    raw_text_lines: list[str] = []
    for page in result.pages:
        for line in (page.lines or []):
            raw_text_lines.append(line.content)
    raw_text = "\n".join(raw_text_lines)

    # Fill gaps with regex rules
    fields = _apply_regex_fallback(fields, raw_text)

    fields["source_file"] = image_path.name
    fields["pipeline"] = "B_FormRecognizer"
    return fields
