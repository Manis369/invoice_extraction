import os
from dotenv import load_dotenv

load_dotenv()

#  Azure Computer Vision 
CV_ENDPOINT: str = os.environ["AZURE_CV_ENDPOINT"].rstrip("/")
CV_KEY: str = os.environ["AZURE_CV_KEY"]

# Azure OpenAI 
OPENAI_ENDPOINT: str = os.environ["AZURE_OPENAI_ENDPOINT"].rstrip("/")
OPENAI_KEY: str = os.environ["AZURE_OPENAI_KEY"]
OPENAI_DEPLOYMENT: str = os.environ.get("AZURE_OPENAI_DEPLOYMENT", "gpt-4o")
OPENAI_API_VERSION: str = os.environ.get("AZURE_OPENAI_API_VERSION", "2024-02-01")

# Azure Document Intelligence 
FORM_RECOGNIZER_ENDPOINT: str = os.environ["AZURE_FORM_RECOGNIZER_ENDPOINT"].rstrip("/")
FORM_RECOGNIZER_KEY: str = os.environ["AZURE_FORM_RECOGNIZER_KEY"]

# Paths 
import pathlib
BASE_DIR = pathlib.Path(__file__).parent
INVOICES_DIR = BASE_DIR / "invoices"
OUTPUT_DIR   = BASE_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

OUTPUT_CSV     = OUTPUT_DIR / "output.csv"
COMPARISON_CSV = OUTPUT_DIR / "comparison_report.csv"

# Field names 
FIELDS = [
    "invoice_number",
    "invoice_date",
    "seller_name",
    "seller_tax_id",
    "client_name",
    "client_tax_id",
    "net_worth",
    "vat",
    "gross_worth",
]
