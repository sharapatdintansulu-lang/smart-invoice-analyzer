"""Formatting helpers for the Streamlit invoice app."""

import csv
import tempfile
from io import StringIO
from pathlib import Path
from typing import Callable, TypeVar

from validate.models import Document

T = TypeVar("T")


def extract_uploaded_file(
    file_bytes: bytes,
    filename: str,
    extractor: Callable[[str], T],
) -> T:
    """Run an extractor on uploaded bytes saved to a temporary file."""
    with tempfile.NamedTemporaryFile(
        suffix=Path(filename).suffix,
        delete=False,
    ) as temporary_file:
        temporary_path = Path(temporary_file.name)
        temporary_file.write(file_bytes)

    try:
        return extractor(str(temporary_path))
    finally:
        temporary_path.unlink(missing_ok=True)


def document_to_tables(
    document: Document,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Return display-ready field and line-item rows for a document."""
    document_date = (
        document.document_date.isoformat() if document.document_date else ""
    )
    fields = [
        {"Field": "Supplier", "Value": document.supplier_name or ""},
        {"Field": "BIN", "Value": document.supplier_bin or ""},
        {"Field": "Number", "Value": document.document_number or ""},
        {"Field": "Date", "Value": document_date},
        {"Field": "Subtotal", "Value": document.subtotal},
        {"Field": "VAT rate", "Value": document.vat_rate},
        {"Field": "VAT amount", "Value": document.vat_amount},
        {"Field": "Total", "Value": document.total},
    ]
    line_items = [
        {
            "name": item.name or "",
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "amount": item.amount,
        }
        for item in document.line_items
    ]
    return fields, line_items


def document_to_csv(document: Document) -> str:
    """Serialize document fields and line items into one CSV download."""
    fields, line_items = document_to_tables(document)
    output = StringIO(newline="")
    columns = [
        "section",
        "field",
        "value",
        "name",
        "quantity",
        "unit_price",
        "amount",
    ]
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    writer.writerows(
        {"section": "field", "field": row["Field"], "value": row["Value"]}
        for row in fields
    )
    writer.writerows({"section": "line_item", **row} for row in line_items)
    return output.getvalue()
