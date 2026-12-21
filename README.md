# Smart Invoice Analyzer

Smart Invoice Analyzer reads photos and PDFs of receipts and invoices in Kazakh, Russian and English,
extracts the key fields into structured JSON and checks them for errors.

Users: accountants and sole proprietors in Kazakhstan who enter invoice data by hand.

## What it does
- Extraction: a multimodal LLM reads the document and returns supplier, BIN/IIN, document number,
  date, line items, subtotal, VAT and total as JSON.
- Validation: rules check that line items sum to the total, VAT matches the rate
  (16% from 1 January 2026, 12% before), BIN/IIN check digit, duplicates and suspicious dates.
- Evaluation: field-level precision/recall/F1 against checked labels, comparison with an
  OCR + regex baseline, detection rate of injected errors and false alarm rate.

## Setup (from a clean machine)
1. Install Python 3.12 and Git.
2. Clone the repository and install the dependencies:

```bash
git clone https://github.com/sharapatdintansulu-lang/smart-invoice-analyzer.git
cd smart-invoice-analyzer
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

3. Copy `.env.example` to `.env` and put your LLM API key there. Never commit `.env`.
4. Run the tests:

```bash
pytest
```

## Usage

### Web app
Start the Streamlit app from the repository root:

```bash
streamlit run app/streamlit_app.py
```

Upload a receipt or invoice (PDF, PNG or JPG). The app shows a preview, the extracted fields,
line items and validation errors, and lets you download the result as CSV.
The app uses the LLM extractor when it is available. Until then, it can load the matching
gold JSON from `eval/gold/` or an uploaded JSON file for a demo.

### Extraction
Put your Gemini API key into `.env` (see `.env.example`):

    LLM_API_KEY=your_key
    LLM_MODEL=gemini-3.5-flash-lite

Extract all documents in `data/documents/` into `eval/predictions/llm/`
(already processed files are skipped, so the run can be restarted):

    python -m extract.run_extraction
## Data
60 documents in total:
- `data/documents/receipt-001.pdf` … `receipt-016.pdf`: 16 real electronic receipts
  (Magnum via Kaspi, Zolotoe Yabloko), our own purchases. They contain no personal data of buyers.
- `data/documents/synthetic-001.png` … `synthetic-044.png`: 44 synthetic receipts and tax invoices
  (28 Russian, 8 Kazakh, 8 English) with fictional companies and a "ОБРАЗЕЦ / SAMPLE" watermark.
  They can be regenerated with:

```bash
python data/generate_synthetic.py
```

- `eval/gold/`: correct answers (gold labels) for every document. See DECISIONS.md (9, 10, 12)
  for how they were made.

## Results
Extraction model: gemini-3.5-flash-lite (Gemini API free tier). All 60 documents were processed with the same model.

| Documents | Precision | Recall | F1 | False alarms of rules on correct documents |
|---|---|---|---|---|
| Real receipts (16) | 0.990 | 0.884 | 0.934 | 3 / 16 |
| Synthetic receipts and invoices (44) | 0.875 | 0.878 | 0.876 | 0 / 44 |

- On real receipts, supplier, BIN, document number, date and total are extracted correctly in all 16 documents.
  All errors are in VAT and subtotal: when VAT is printed only per line item (Magnum receipts),
  the model often leaves the total VAT empty, and subtotal cannot be computed.
- Real receipts are electronic PDFs with a text layer; synthetic documents are images, which is harder.
- The 3 false alarms are caused by VAT printed before reward points or gift cards (see DECISIONS.md, 10).
- The OCR + regex baseline was planned but not completed in time.
- Limitations: gold labels for real receipts were made with AI help and checked by hand;
  the injected-error check uses only a small example set.

## Libraries and tools
- pydantic, pytest
- Streamlit, Pillow, pypdfium2
- Google Gemini API (google-genai), python-dotenv

## Team
- Maira Shadissapar: extraction pipeline (LLM) and baseline
- Tansulu Sharapatdin: validation rules, evaluation script, tests
- Malika Muradova: dataset and labelling, user interface, README

## Evaluation

The evaluation compares predictions with the gold labels in `eval/gold/`.
Predictions are saved by the extractor to `eval/predictions/llm/` and by the baseline
to `eval/predictions/baseline/`.

Run the LLM extraction batch (existing predictions are skipped):

```bash
python -m extract.run_extraction
```

```bash
python eval/run_eval.py
```

Compare several prediction folders by passing them after `--predictions`:

```bash
python eval/run_eval.py --predictions eval/predictions/llm eval/predictions/baseline
```

The script prints per-field metrics for each system, followed by a comparison
of overall precision, recall and F1.