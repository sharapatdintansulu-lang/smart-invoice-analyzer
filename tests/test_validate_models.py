from datetime import date

from validate.models import Document, LineItem


def test_document_defaults_to_empty_line_items():
    document = Document()

    assert document.line_items == []


def test_document_accepts_line_items_and_date():
    document = Document(
        document_date="2026-01-20",
        line_items=[
            {
                "name": "Consulting",
                "quantity": 2,
                "unit_price": 5000,
                "amount": 10000,
            }
        ],
    )

    assert document.document_date == date(2026, 1, 20)
    assert document.line_items == [
        LineItem(name="Consulting", quantity=2, unit_price=5000, amount=10000)
    ]


def test_optional_fields_default_to_none():
    item = LineItem()

    assert item.name is None
    assert item.quantity is None
    assert item.unit_price is None
    assert item.amount is None
