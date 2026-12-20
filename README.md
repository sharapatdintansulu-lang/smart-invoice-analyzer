# Smart Invoice Analyzer

Smart Invoice Analyzer reads photos and PDFs of receipts and invoices in Kazakh, Russian and English,
extracts the key fields into structured JSON and checks them for errors.

Users: accountants and sole proprietors in Kazakhstan who enter invoice data by hand.

## What it does
- Extraction: a multimodal LLM reads the document and returns supplier, BIN/IIN, document number,
  date, line items, subtotal, VAT and total as JSON.
- Validation: rules check that line items sum to the total, VAT matches the rate
  (16% from 1 January 2026, 12% before), BIN/IIN check digit, duplicates and suspicious dates.
- Evaluation: field-level precision/recall/F1 against hand-checked labels, comparison with an
  OCR + regex baseline, detection rate of injected errors and false alarm rate.

## Setup (from a clean machine)
1. Install Python 3.12 and Git.
2. Clone and install:
   git clone https://github.com/sharapatdintansulu-lang/smart-invoice-analyzer.git
   cd smart-invoice-analyzer
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
3. Copy .env.example to .env and put your LLM API key there. Never commit .env.
4. Run the tests: pytest

## Usage
Start the Streamlit app from the repository root:

```bash
streamlit run app/streamlit_app.py
```

The app uses the invoice extractor when available. Until then, use a matching
JSON file from `eval/gold/` or upload extracted JSON to preview and validate data.

## Data
- data/documents/: 16 real electronic receipts (Magnum via Kaspi, Zolotoe Yabloko), our own purchases.
  They contain no personal data of buyers.
- eval/gold/: correct answers (gold labels) for each document, see DECISIONS.md (9, 10).
- Synthetic documents: run `python data/generate_synthetic.py` to generate 44
  watermarked receipt and tax-invoice images and corresponding gold labels.

## Results
TODO: fill in after the LLM and baseline predictions are ready.

## Libraries and tools
- pydantic, pytest, Streamlit
- TODO: LLM API, Tesseract/pytesseract

## Team
- Maira Shadissapar: extraction pipeline (LLM) and baseline
- Tansulu Sharapatdin: validation rules, evaluation script, tests
- Malika Muradova: dataset and labelling, user interface, README

## Evaluation

Run the evaluation against the bundled LLM predictions by default:

```powershell
python eval/run_eval.py
```

Compare multiple prediction folders by passing them after `--predictions`:

```powershell
python eval/run_eval.py --predictions eval/predictions/llm eval/predictions/baseline
```

The script prints per-field metrics for each system, followed by a comparison
of overall precision, recall, and F1.