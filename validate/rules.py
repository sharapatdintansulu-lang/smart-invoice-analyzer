from datetime import date
from typing import Iterable

from validate.models import Document


def check_total(doc: Document) -> list[str]:
    """Check that line item amounts match the subtotal or total."""
    if not doc.line_items:
        return []

    line_total = sum(
        item.amount
        for item in doc.line_items
        if item.amount is not None
    )

    matches_subtotal = (
        doc.subtotal is not None
        and abs(line_total - doc.subtotal) <= 1
    )
    matches_total = (
        doc.total is not None
        and abs(line_total - doc.total) <= 1
    )

    if matches_subtotal or matches_total:
        return []
    if doc.subtotal is None and doc.total is None:
        return []
    return ["Line item amount does not match subtotal or total"]


def check_vat(doc: Document) -> list[str]:
    """Check VAT amount against the applicable Kazakh VAT rate."""
    if doc.document_date is None or doc.subtotal is None or doc.vat_amount is None:
        return []

    rate = 16.0 if doc.document_date >= date(2026, 1, 1) else 12.0
    expected_vat = doc.subtotal * rate / 100

    if abs(doc.vat_amount - expected_vat) <= 1:
        return []
    return ["VAT amount does not match the applicable VAT rate"]


def check_date(doc: Document) -> list[str]:
    """Check that the document date exists and is within the allowed range."""
    if doc.document_date is None:
        return ["Document date is missing"]

    today = date.today()
    if doc.document_date > today:
        return ["Document date is in the future"]

    earliest_date = _subtract_five_calendar_years(today)
    if doc.document_date < earliest_date:
        return ["Document date is older than 5 years"]
    return []


def check_duplicate(
    doc: Document,
    previous_docs: Iterable[Document],
) -> list[str]:
    """Check for a duplicate supplier BIN, document number, and date."""
    if (
        doc.supplier_bin is None
        or doc.document_number is None
        or doc.document_date is None
    ):
        return []

    for previous in previous_docs:
        if (
            previous.supplier_bin == doc.supplier_bin
            and previous.document_number == doc.document_number
            and previous.document_date == doc.document_date
        ):
            return ["Duplicate document"]
    return []


def check_bin(bin: str | None) -> list[str]:
    """Check a Kazakhstan BIN/IIN's length and check digit."""
    if bin is None or len(bin) != 12 or not bin.isdigit():
        return ["BIN/IIN must contain exactly 12 digits"]

    first_11 = bin[:11]
    expected = sum(
        int(digit) * weight
        for digit, weight in zip(first_11, range(1, 12))
    ) % 11

    if expected == 10:
        expected = sum(
            int(digit) * weight
            for digit, weight in zip(
                first_11,
                (3, 4, 5, 6, 7, 8, 9, 10, 11, 1, 2),
            )
        ) % 11

    if expected == 10 or expected != int(bin[11]):
        return ["Invalid BIN/IIN check digit"]
    return []


def validate_document(
    doc: Document,
    previous_docs: Iterable[Document],
) -> list[str]:
    """Run every document validation rule and return all errors."""
    errors = []
    errors.extend(check_total(doc))
    errors.extend(check_vat(doc))
    errors.extend(check_date(doc))
    errors.extend(check_duplicate(doc, previous_docs))

    if doc.supplier_bin is not None:
        errors.extend(check_bin(doc.supplier_bin))
    if doc.buyer_bin is not None:
        errors.extend(check_bin(doc.buyer_bin))

    return errors


def _subtract_five_calendar_years(today: date) -> date:
    """Subtract five years, handling February 29 safely."""
    try:
        return today.replace(year=today.year - 5)
    except ValueError:
        return today.replace(year=today.year - 5, day=28)
