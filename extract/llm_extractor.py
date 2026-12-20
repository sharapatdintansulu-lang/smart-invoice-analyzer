"""Extract invoice and receipt data with the Gemini API."""

import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from validate.models import Document

_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}
_MAX_ATTEMPTS = 5
_RETRY_DELAY_SECONDS = 2
_EXTRACTION_PROMPT = """Extract the invoice or receipt into the supplied JSON schema.
The source document may be in Russian, Kazakh, or English. Preserve names and
item descriptions in the original language. In supplier_name and buyer_name,
abbreviate "Товарищество с ограниченной ответственностью" as "ТОО" and
"Индивидуальный предприниматель" as "ИП". Remove quotation marks from these
names; for example, use ТОО ЯБЛОКО БЬЮТИ МАРКЕТ KZ. Dates must use YYYY-MM-DD.
Return numbers without spaces or currency symbols. Express VAT rate as a
percent number (16 or 12). Represent discounts as line items with negative
amounts. Use null for missing scalar fields and an empty array when there are
no line items. Do not invent values."""


def extract(path: str | Path) -> Document:
    """Extract structured invoice or receipt data from a PDF or image."""
    file_path = Path(path)
    mime_type = _MIME_TYPES.get(file_path.suffix.lower())
    if mime_type is None:
        raise ValueError(f"Unsupported document type: {file_path.suffix or '(none)'}")

    load_dotenv()
    api_key = os.getenv("LLM_API_KEY")
    model = os.getenv("LLM_MODEL")
    if not api_key or not model:
        raise ValueError("LLM_API_KEY and LLM_MODEL must be set")

    client = genai.Client(api_key=api_key)
    file_part = types.Part.from_bytes(data=file_path.read_bytes(), mime_type=mime_type)
    contents = [file_part, _EXTRACTION_PROMPT]

    for attempt in range(_MAX_ATTEMPTS):
        try:
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=Document,
                ),
            )
            parsed = response.parsed
            if parsed is not None:
                document = Document.model_validate(parsed)
            elif response.text:
                document = Document.model_validate(json.loads(response.text))
            else:
                raise ValueError("Gemini returned no structured document")

            if (
                document.subtotal is None
                and document.total is not None
                and document.vat_amount is not None
            ):
                document.subtotal = round(document.total - document.vat_amount, 2)
            return document
        except errors.APIError as error:
            if error.code not in (429, 500, 503) or attempt == _MAX_ATTEMPTS - 1:
                raise
            time.sleep(_RETRY_DELAY_SECONDS * (2**attempt))

    raise RuntimeError("Gemini extraction did not complete")
