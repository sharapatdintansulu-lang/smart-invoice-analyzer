from datetime import date, timedelta

from validate.models import Document, LineItem
from validate.rules import check_date, check_duplicate, check_total, check_vat


def test_check_total_accepts_subtotal_within_tolerance():
    doc = Document(
        line_items=[
            LineItem(amount=500),
            LineItem(amount=499),
        ],
        subtotal=1000,
    )

    assert check_total(doc) == []


def test_check_total_accepts_matching_total_when_subtotal_differs():
    doc = Document(
        line_items=[LineItem(amount=100), LineItem(amount=200)],
        subtotal=250,
        total=300,
    )

    assert check_total(doc) == []


def test_check_total_reports_mismatch():
    doc = Document(
        line_items=[LineItem(amount=100)],
        subtotal=200,
        total=200,
    )

    assert check_total(doc) == ["Line item amount does not match subtotal or total"]


def test_check_vat_uses_16_percent_from_2026():
    doc = Document(
        document_date=date(2026, 1, 1),
        subtotal=1000,
        vat_amount=160,
    )

    assert check_vat(doc) == []


def test_check_vat_uses_12_percent_before_2026():
    doc = Document(
        document_date=date(2025, 12, 31),
        subtotal=1000,
        vat_amount=120,
    )

    assert check_vat(doc) == []


def test_check_vat_reports_mismatch():
    doc = Document(
        document_date=date(2026, 1, 1),
        subtotal=1000,
        vat_amount=120,
    )

    assert check_vat(doc) == ["VAT amount does not match the applicable VAT rate"]


def test_check_date_reports_missing_date():
    assert check_date(Document()) == ["Document date is missing"]


def test_check_date_reports_future_date():
    future = date.today() + timedelta(days=1)

    assert check_date(Document(document_date=future)) == [
        "Document date is in the future"
    ]


def test_check_date_reports_date_older_than_five_years():
    old = date.today().replace(year=date.today().year - 6)

    assert check_date(Document(document_date=old)) == [
        "Document date is older than 5 years"
    ]


def test_check_duplicate_finds_matching_document():
    previous = Document(
        supplier_bin="123456789012",
        document_number="INV-1",
        document_date=date(2026, 1, 20),
    )
    current = Document(
        supplier_bin="123456789012",
        document_number="INV-1",
        document_date=date(2026, 1, 20),
    )

    assert check_duplicate(current, [previous]) == ["Duplicate document"]


def test_check_duplicate_ignores_missing_identity_fields():
    assert check_duplicate(Document(), [Document()]) == []
