"""Streamlit interface for extracting and validating invoices."""

import sys
from pathlib import Path

import pypdfium2 as pdfium
import streamlit as st
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.helpers import document_to_csv, document_to_tables, extract_uploaded_file
from validate.models import Document
from validate.rules import validate_document

try:
    from extract.llm_extractor import extract
except ModuleNotFoundError as exc:
    if exc.name not in {"extract", "extract.llm_extractor"}:
        raise
    extract = None


def main() -> None:
    """Render the upload, extraction, validation, and export workflow."""
    st.set_page_config(page_title="Smart Invoice Analyzer", page_icon="🧾")
    st.title("Smart Invoice Analyzer")
    st.write("Upload a receipt or invoice to extract and validate its details.")

    uploaded_file = st.file_uploader(
        "Receipt or invoice",
        type=["pdf", "png", "jpg", "jpeg"],
    )
    if uploaded_file is None:
        return

    file_bytes = uploaded_file.getvalue()
    if uploaded_file.name.lower().endswith(".pdf"):
        pdf_document = pdfium.PdfDocument(file_bytes)
        try:
            first_page = pdf_document[0]
            try:
                bitmap = first_page.render(scale=2)
                try:
                    st.image(
                        bitmap.to_pil(),
                        caption=f"{uploaded_file.name} (page 1)",
                        use_container_width=True,
                    )
                finally:
                    bitmap.close()
            finally:
                first_page.close()
        finally:
            pdf_document.close()
    else:
        st.image(file_bytes, caption=uploaded_file.name, use_container_width=True)

    matching_gold = ROOT / "eval" / "gold" / f"{Path(uploaded_file.name).stem}.json"
    demo_sources = []
    if extract is not None:
        demo_sources.append("Extract from document")
    if matching_gold.is_file():
        demo_sources.append("Use matching gold JSON")
    demo_sources.append("Upload JSON file")

    if extract is None:
        st.info(
            "The invoice extractor is not available yet. Use a matching gold JSON "
            "file or upload JSON to try the demo."
        )
    source = st.radio("Data source", demo_sources)

    document = None
    if source == "Extract from document":
        if st.button("Extract document"):
            try:
                with st.spinner("Extracting document..."):
                    extracted = extract_uploaded_file(
                        file_bytes,
                        uploaded_file.name,
                        extract,
                    )
                if isinstance(extracted, Document):
                    document = extracted
                elif isinstance(extracted, dict):
                    document = Document.model_validate(extracted)
                elif isinstance(extracted, (str, bytes)):
                    document = Document.model_validate_json(extracted)
                else:
                    raise TypeError(
                        "The extractor must return a Document, a mapping, or JSON."
                    )
            except (TypeError, ValueError, ValidationError) as exc:
                st.error(f"Could not extract document data: {exc}")
            else:
                st.session_state["extracted_document"] = {
                    "filename": uploaded_file.name,
                    "data": document.model_dump(mode="json"),
                }

        stored_result = st.session_state.get("extracted_document")
        if (
            stored_result
            and stored_result["filename"] == uploaded_file.name
        ):
            document = Document.model_validate(stored_result["data"])
    else:
        if source == "Use matching gold JSON":
            json_content = matching_gold.read_bytes()
        else:
            json_file = st.file_uploader(
                "Upload extracted document JSON",
                type=["json"],
                key="document_json",
            )
            if json_file is None:
                st.info("Select a JSON file to display extracted document data.")
                return
            json_content = json_file.getvalue()

        try:
            document = Document.model_validate_json(json_content)
        except ValidationError as exc:
            st.error(f"Could not read document JSON: {exc}")
            return

    if document is None:
        st.info("Choose a data source to display the extracted document.")
        return

    st.subheader("Document fields")
    fields, line_items = document_to_tables(document)
    st.dataframe(fields, hide_index=True, use_container_width=True)

    st.subheader("Line items")
    if line_items:
        st.dataframe(line_items, hide_index=True, use_container_width=True)
    else:
        st.info("No line items were extracted.")

    st.subheader("Validation")
    errors = validate_document(document, [])
    if errors:
        for error in errors:
            st.error(error)
    else:
        st.success("No errors found")

    st.download_button(
        "Download fields and line items as CSV",
        data=document_to_csv(document),
        file_name=f"{Path(uploaded_file.name).stem}.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    main()
