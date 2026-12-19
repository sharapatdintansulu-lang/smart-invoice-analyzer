# PLAN — Smart Invoice Analyzer

## Problem and user
Accountants and sole proprietors in Kazakhstan type invoice and receipt data by hand.
Documents come in Kazakh, Russian and English and often contain errors.

## What the product does
1. User uploads a photo or PDF of an invoice / receipt.
2. A multimodal LLM extracts fields into structured JSON.
3. Validation rules check the data and report errors.
4. Results are shown as a table and can be exported to CSV.

## Fields to extract
supplier_name, supplier_bin, buyer_name, buyer_bin, document_number, document_date,
currency, line_items (name, quantity, unit_price, amount), subtotal, vat_rate, vat_amount, total

## Validation rules
- Sum of line items equals subtotal / total
- VAT is calculated correctly (16% from 1 Jan 2026, 12% before; reduced rates are possible)
- BIN/IIN is 12 digits with a valid check digit
- Duplicate document (same supplier + number + date)
- Suspicious date (in the future or very old)

## Evaluation
- Hand-labelled test set of 60–100 documents
- Field-level precision / recall / F1
- Share of injected errors detected
- Baseline: OCR (Tesseract) + regular expressions vs LLM

## Architecture
- extract/  — LLM extraction and OCR baseline
- validate/ — validation rules
- eval/     — labelled data and evaluation script
- app/      — Streamlit interface
- tests/    — unit tests

## Roles
- Maira: extraction pipeline (LLM) and baseline
- Tansulu: validation rules, evaluation script, tests
- Malika: dataset and labelling, user interface, README

## Milestones
1. Repository and required files
2. End-to-end MVP: Russian receipt + tax invoice, 3–4 rules
3. Labelled dataset and evaluation script
4. Baseline comparison, Kazakh and English documents, CSV export
5. README, REFLECTION.md, tag v1.0