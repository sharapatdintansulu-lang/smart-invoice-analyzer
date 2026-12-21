import csv
from datetime import date
from io import StringIO
from pathlib import Path

import pytest

from app.helpers import (
    document_to_csv,
    document_to_tables,
    extract_uploaded_file,
)
from validate.models import Document, LineItem


@pytest.mark.parametrize("suffix", [".pdf", ".png", ".jpg"])
def test_extract_uploaded_file_preserves_suffix_and_cleans_up(suffix):
    file_bytes = b"uploaded document"
    temporary_paths = []

    def extractor(path):
        temporary_path = Path(path)
        temporary_paths.append(temporary_path)
        assert temporary_path.suffix == suffix
        assert temporary_path.read_bytes() == file_bytes
        return "extracted"

    result = extract_uploaded_file(file_bytes, f"invoice{suffix}", extractor)

    assert result == "extracted"
    assert len(temporary_paths) == 1
    assert not temporary_paths[0].exists()


def test_extract_uploaded_file_cleans_up_when_extractor_fails():
    temporary_paths = []

    def extractor(path):
        temporary_paths.append(Path(path))
        raise RuntimeError("extraction failed")

    with pytest.raises(RuntimeError, match="extraction failed"):
        extract_uploaded_file(b"document", "invoice.pdf", extractor)

    assert len(temporary_paths) == 1
    assert not temporary_paths[0].exists()


def test_document_to_tables_includes_requested_fields_and_line_items():
    document = Document(
        supplier_name="North, Inc.",
        supplier_bin="123456789013",
        document_number="INV-1",
        document_date=date(2026, 3, 15),
        line_items=[LineItem(name="Widget", quantity=2, unit_price=50, amount=100)],
        subtotal=100,
        vat_rate=16,
        vat_amount=16,
        total=116,
    )

    fields, line_items = document_to_tables(document)

    assert fields == [
        {"Field": "Supplier", "Value": "North, Inc."},
        {"Field": "BIN", "Value": "123456789013"},
        {"Field": "Number", "Value": "INV-1"},
        {"Field": "Date", "Value": "2026-03-15"},
        {"Field": "Subtotal", "Value": 100},
        {"Field": "VAT rate", "Value": 16},
        {"Field": "VAT amount", "Value": 16},
        {"Field": "Total", "Value": 116},
    ]
    assert line_items == [
        {"name": "Widget", "quantity": 2, "unit_price": 50, "amount": 100}
    ]


def test_document_to_tables_shows_blank_optional_text_fields():
    fields, line_items = document_to_tables(Document())

    assert fields[0] == {"Field": "Supplier", "Value": ""}
    assert fields[3] == {"Field": "Date", "Value": ""}
    assert line_items == []


def test_document_to_csv_exports_fields_and_line_items():
    document = Document(
        supplier_name="North, Inc.",
        line_items=[LineItem(name="Widget", quantity=2, unit_price=50, amount=100)],
    )

    rows = list(csv.DictReader(StringIO(document_to_csv(document))))

    assert rows[0]["section"] == "field"
    assert rows[0]["field"] == "Supplier"
    assert rows[0]["value"] == "North, Inc."
    item_rows = [row for row in rows if row["section"] == "line_item"]
    assert item_rows == [
        {
            "section": "line_item",
            "field": "",
            "value": "",
            "name": "Widget",
            "quantity": "2.0",
            "unit_price": "50.0",
            "amount": "100.0",
        }
    ]
