from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    """One extracted line item from an invoice or receipt."""

    name: Optional[str] = None
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    amount: Optional[float] = None


class Document(BaseModel):
    """Extracted fields from an invoice or receipt."""

    supplier_name: Optional[str] = None
    supplier_bin: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_bin: Optional[str] = None
    document_number: Optional[str] = None
    document_date: Optional[date] = None
    currency: Optional[str] = None
    line_items: list[LineItem] = Field(default_factory=list)
    subtotal: Optional[float] = None
    vat_rate: Optional[float] = None
    vat_amount: Optional[float] = None
    total: Optional[float] = None
