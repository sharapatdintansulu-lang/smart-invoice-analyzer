"""Generate reproducible synthetic receipts and tax invoices for evaluation."""

from __future__ import annotations

import json
import random
import sys
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from validate.models import Document, LineItem
from validate.rules import check_bin, validate_document

SEED = 20261220
START_DATE = date(2025, 6, 1)
END_DATE = date(2026, 12, 15)
FONT_CANDIDATES = (
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    Path("/usr/share/fonts/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
    Path("/Library/Fonts/DejaVuSans.ttf"),
    Path("C:/Windows/Fonts/DejaVuSans.ttf"),
    Path("C:/Windows/Fonts/DejaVuSans-Bold.ttf"),
)
LOCALES = ("ru",) * 28 + ("kk",) * 8 + ("en",) * 8
COPY = {
    "ru": {
        "receipt": "КАССОВЫЙ ЧЕК",
        "invoice": "СЧЕТ-ФАКТУРА",
        "supplier": "Поставщик",
        "buyer": "Покупатель",
        "bin": "БИН",
        "number": "Документ №",
        "date": "Дата",
        "item": "Наименование",
        "qty": "Кол-во",
        "price": "Цена",
        "amount": "Сумма",
        "subtotal": "Сумма без НДС",
        "vat": "НДС",
        "total": "ИТОГО",
        "items": ("Чай травяной", "Керамическая кружка", "Блокнот в клетку", "Мёд цветочный"),
    },
    "kk": {
        "receipt": "САУДА ЧЕГІ",
        "invoice": "ШОТ-ФАКТУРА",
        "supplier": "Жеткізуші",
        "buyer": "Сатып алушы",
        "bin": "БСН",
        "number": "Құжат №",
        "date": "Күні",
        "item": "Атауы",
        "qty": "Саны",
        "price": "Бағасы",
        "amount": "Сомасы",
        "subtotal": "ҚҚС-сыз сома",
        "vat": "ҚҚС",
        "total": "БАРЛЫҒЫ",
        "items": ("Шөп шайы", "Керамикалық кесе", "Тор көз дәптер", "Гүл балы"),
    },
    "en": {
        "receipt": "RETAIL RECEIPT",
        "invoice": "TAX INVOICE",
        "supplier": "Supplier",
        "buyer": "Buyer",
        "bin": "BIN",
        "number": "Document no.",
        "date": "Date",
        "item": "Description",
        "qty": "Qty",
        "price": "Unit price",
        "amount": "Amount",
        "subtotal": "Subtotal",
        "vat": "VAT",
        "total": "TOTAL",
        "items": ("Herbal tea", "Ceramic mug", "Grid notebook", "Flower honey"),
    },
}


def _find_fonts() -> tuple[Path, Path]:
    """Find regular and bold DejaVu Sans font files."""
    regular_candidates = (FONT_CANDIDATES[0], FONT_CANDIDATES[2], FONT_CANDIDATES[4], FONT_CANDIDATES[5])
    bold_candidates = (FONT_CANDIDATES[1], FONT_CANDIDATES[3], FONT_CANDIDATES[4], FONT_CANDIDATES[6])
    regular = next((path for path in regular_candidates if path.is_file()), None)
    bold = next((path for path in bold_candidates if path.is_file()), None)
    if regular is None or bold is None:
        raise FileNotFoundError(
            "DejaVu Sans fonts are required; install fonts-dejavu-core and rerun."
        )
    return regular, bold


def _generate_bin(rng: random.Random) -> str:
    """Generate and verify a valid 12-digit BIN using the project rule."""
    while True:
        first_eleven = "".join(str(rng.randrange(10)) for _ in range(11))
        check_digit = sum(
            int(digit) * weight
            for digit, weight in zip(first_eleven, range(1, 12))
        ) % 11
        if check_digit == 10:
            check_digit = sum(
                int(digit) * weight
                for digit, weight in zip(
                    first_eleven, (3, 4, 5, 6, 7, 8, 9, 10, 11, 1, 2)
                )
            ) % 11
        if check_digit == 10:
            continue
        bin_number = f"{first_eleven}{check_digit}"
        if not check_bin(bin_number):
            return bin_number


def _format_money(amount: float | int) -> str:
    """Format a monetary value with two decimal places."""
    return f"{amount:,.2f}"


def _create_document(
    index: int,
    locale: str,
    is_invoice: bool,
    rng: random.Random,
) -> Document:
    """Build a synthetic, internally consistent document."""
    date_span = (END_DATE - START_DATE).days
    document_date = START_DATE + timedelta(days=rng.randint(0, date_span))
    line_items = []
    for item_index in range(rng.randint(2, 4)):
        quantity = rng.randint(1, 3)
        unit_price = rng.randrange(350, 12501, 50)
        amount = quantity * unit_price
        line_items.append(
            LineItem(
                name=COPY[locale]["items"][item_index],
                quantity=quantity,
                unit_price=unit_price,
                amount=amount,
            )
        )

    total = sum(item.amount or 0 for item in line_items)
    has_vat = is_invoice or index % 4 != 0
    if has_vat:
        vat_rate = 16 if document_date >= date(2026, 1, 1) else 12
        vat_amount_decimal = (
            Decimal(total) * Decimal(vat_rate) / Decimal(100 + vat_rate)
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        subtotal = float(Decimal(total) - vat_amount_decimal)
        vat_amount = float(vat_amount_decimal)
    else:
        vat_rate = None
        subtotal = None
        vat_amount = None

    if locale == "ru":
        supplier_name = (
            f"Магазин «Учебная лавка {index:03d}»"
            if not is_invoice
            else f"ТОО «Учебный поставщик {index:03d}»"
        )
        buyer_name = f"ТОО «Учебный покупатель {index:03d}»" if is_invoice else None
    elif locale == "kk":
        supplier_name = (
            f"«Үлгі дүкені {index:03d}»"
            if not is_invoice
            else f"«Оқу жеткізушісі {index:03d}» ЖШС"
        )
        buyer_name = f"«Оқу сатып алушысы {index:03d}» ЖШС" if is_invoice else None
    else:
        supplier_name = (
            f"Sample Corner Shop {index:03d}"
            if not is_invoice
            else f"Fictional Supply House {index:03d}"
        )
        buyer_name = f"Fictional Buyer Company {index:03d}" if is_invoice else None

    document = Document(
        supplier_name=supplier_name,
        supplier_bin=_generate_bin(rng),
        buyer_name=buyer_name,
        buyer_bin=_generate_bin(rng) if is_invoice else None,
        document_number=f"SYN-{index:03d}",
        document_date=document_date,
        currency="KZT",
        line_items=line_items,
        subtotal=subtotal,
        vat_rate=vat_rate,
        vat_amount=vat_amount,
        total=total,
    )
    errors = validate_document(document, [])
    if errors:
        raise ValueError(f"Generated document {index:03d} failed validation: {errors}")
    return document


def _draw_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    xy: tuple[int, int],
    font: ImageFont.FreeTypeFont,
    max_width: int,
    fill: str,
    line_height: int,
) -> int:
    """Draw text wrapped to the image width and return the next y position."""
    words = text.split()
    lines = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textlength(candidate, font=font) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    x, y = xy
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += line_height
    return y


def _render_document(
    document: Document,
    locale: str,
    is_invoice: bool,
    regular_path: Path,
    bold_path: Path,
) -> Image.Image:
    """Render a document as a readable, watermarked PNG image."""
    width = 1000 if is_invoice else 860
    row_height = 66
    height = 850 + row_height * len(document.line_items)
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    regular = ImageFont.truetype(str(regular_path), 25)
    small = ImageFont.truetype(str(regular_path), 21)
    bold = ImageFont.truetype(str(bold_path), 31)
    title = ImageFont.truetype(str(bold_path), 38)
    copy = COPY[locale]
    margin = 52
    y = 42

    title_text = copy["invoice"] if is_invoice else copy["receipt"]
    draw.text((margin, y), title_text, font=title, fill="#192d4a")
    y += 72
    draw.text((margin, y), "ОБРАЗЕЦ / SAMPLE", font=bold, fill="#bd3030")
    y += 62
    y = _draw_wrapped(
        draw,
        f'{copy["supplier"]}: {document.supplier_name}',
        (margin, y),
        regular,
        width - 2 * margin,
        "#202020",
        36,
    )
    y = _draw_wrapped(
        draw,
        f'{copy["bin"]}: {document.supplier_bin}',
        (margin, y + 5),
        regular,
        width - 2 * margin,
        "#202020",
        36,
    )
    if document.buyer_name:
        y = _draw_wrapped(
            draw,
            f'{copy["buyer"]}: {document.buyer_name}',
            (margin, y + 5),
            regular,
            width - 2 * margin,
            "#202020",
            36,
        )
        y = _draw_wrapped(
            draw,
            f'{copy["bin"]}: {document.buyer_bin}',
            (margin, y + 5),
            regular,
            width - 2 * margin,
            "#202020",
            36,
        )

    date_text = document.document_date.strftime("%Y-%m-%d")
    y += 12
    draw.text(
        (margin, y),
        f'{copy["number"]}: {document.document_number}    {copy["date"]}: {date_text}',
        font=small,
        fill="#303030",
    )
    y += 54
    draw.line((margin, y, width - margin, y), fill="#9aa5b1", width=2)
    y += 16
    draw.text((margin, y), copy["item"], font=bold, fill="#192d4a")
    draw.text((width - 360, y), copy["qty"], font=bold, fill="#192d4a")
    draw.text((width - 260, y), copy["price"], font=bold, fill="#192d4a")
    draw.text((width - 125, y), copy["amount"], font=bold, fill="#192d4a")
    y += 48
    for item in document.line_items:
        y = _draw_wrapped(
            draw,
            item.name or "",
            (margin, y),
            small,
            width - 410,
            "#202020",
            30,
        )
        draw.text((width - 360, y - 30), str(int(item.quantity or 0)), font=small, fill="#202020")
        draw.text((width - 260, y - 30), _format_money(item.unit_price or 0), font=small, fill="#202020")
        draw.text((width - 125, y - 30), _format_money(item.amount or 0), font=small, fill="#202020")
        y += max(16, row_height - 30)

    y += 10
    draw.line((margin, y, width - margin, y), fill="#9aa5b1", width=2)
    y += 22
    if document.subtotal is not None:
        draw.text(
            (margin, y),
            f'{copy["subtotal"]}: {_format_money(document.subtotal)} KZT',
            font=regular,
            fill="#202020",
        )
        y += 42
        draw.text(
            (margin, y),
            f'{copy["vat"]} {document.vat_rate:g}%: {_format_money(document.vat_amount or 0)} KZT',
            font=regular,
            fill="#202020",
        )
        y += 46
    draw.text(
        (margin, y),
        f'{copy["total"]}: {_format_money(document.total or 0)} KZT',
        font=bold,
        fill="#192d4a",
    )

    watermark = Image.new("RGBA", image.size, (255, 255, 255, 0))
    watermark_draw = ImageDraw.Draw(watermark)
    watermark_font = ImageFont.truetype(str(bold_path), 72)
    watermark_text = "ОБРАЗЕЦ / SAMPLE"
    text_box = watermark_draw.textbbox((0, 0), watermark_text, font=watermark_font)
    text_width = text_box[2] - text_box[0]
    text_height = text_box[3] - text_box[1]
    watermark_draw.text(
        ((width - text_width) / 2, (height - text_height) / 2),
        watermark_text,
        font=watermark_font,
        fill=(190, 35, 35, 48),
    )
    image = Image.alpha_composite(image.convert("RGBA"), watermark.rotate(24, resample=Image.Resampling.BICUBIC))
    return image.convert("RGB")


def main() -> None:
    """Generate 44 PNG documents and their validated gold JSON files."""
    rng = random.Random(SEED)
    locales = list(LOCALES)
    rng.shuffle(locales)
    invoice_indices = set(rng.sample(range(1, 45), 16))
    regular_path, bold_path = _find_fonts()
    image_dir = ROOT / "data" / "documents"
    gold_dir = ROOT / "eval" / "gold"
    image_dir.mkdir(parents=True, exist_ok=True)
    gold_dir.mkdir(parents=True, exist_ok=True)

    previous_documents = []
    for index, locale in enumerate(locales, start=1):
        is_invoice = index in invoice_indices
        document = _create_document(index, locale, is_invoice, rng)
        errors = validate_document(document, previous_documents)
        if errors:
            raise ValueError(f"Generated document {index:03d} failed validation: {errors}")
        previous_documents.append(document)

        image = _render_document(document, locale, is_invoice, regular_path, bold_path)
        stem = f"synthetic-{index:03d}"
        image.save(image_dir / f"{stem}.png", format="PNG", optimize=True)
        (gold_dir / f"{stem}.json").write_text(
            document.model_dump_json(indent=2) + "\n",
            encoding="utf-8",
        )

    print("Generated 44 synthetic documents (28 Russian, 8 Kazakh, 8 English).")


if __name__ == "__main__":
    main()
