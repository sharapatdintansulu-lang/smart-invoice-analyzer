from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from google.genai import errors

from extract import llm_extractor
from validate.models import Document


def _client_with_response(response):
    client = Mock()
    client.models.generate_content.return_value = response
    return client


def test_extract_sends_pdf_bytes_and_document_schema(monkeypatch, tmp_path):
    path = tmp_path / "receipt.PDF"
    path.write_bytes(b"pdf data")
    expected = Document(
        supplier_name="Example",
        document_date=date(2026, 1, 2),
        total=12.5,
    )
    client = _client_with_response(SimpleNamespace(parsed=expected, text=None))
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_extractor.genai, "Client", Mock(return_value=client))

    result = llm_extractor.extract(path)

    assert result == expected
    llm_extractor.genai.Client.assert_called_once_with(api_key="test-key")
    call = client.models.generate_content.call_args.kwargs
    assert call["model"] == "test-model"
    assert call["contents"][0].inline_data.data == b"pdf data"
    assert call["contents"][0].inline_data.mime_type == "application/pdf"
    assert call["config"].response_schema is Document
    assert call["config"].response_mime_type == "application/json"


@pytest.mark.parametrize(
    ("suffix", "mime_type"),
    [(".png", "image/png"), (".jpg", "image/jpeg"), (".jpeg", "image/jpeg")],
)
def test_extract_sends_image_with_matching_mime_type(
    monkeypatch, tmp_path, suffix, mime_type
):
    path = tmp_path / f"receipt{suffix}"
    path.write_bytes(b"image data")
    client = _client_with_response(SimpleNamespace(parsed={}, text=None))
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_extractor.genai, "Client", Mock(return_value=client))

    result = llm_extractor.extract(path)

    assert result == Document()
    part = client.models.generate_content.call_args.kwargs["contents"][0]
    assert part.inline_data.data == b"image data"
    assert part.inline_data.mime_type == mime_type


def test_extract_uses_json_text_when_parsed_response_is_unavailable(
    monkeypatch, tmp_path
):
    path = tmp_path / "receipt.png"
    path.write_bytes(b"image data")
    client = _client_with_response(
        SimpleNamespace(parsed=None, text='{"supplier_name": "Example"}')
    )
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_extractor.genai, "Client", Mock(return_value=client))

    assert llm_extractor.extract(path) == Document(supplier_name="Example")


@pytest.mark.parametrize("missing", ["LLM_API_KEY", "LLM_MODEL"])
def test_extract_requires_api_configuration(monkeypatch, tmp_path, missing):
    path = tmp_path / "receipt.pdf"
    path.write_bytes(b"pdf data")
    monkeypatch.setattr(llm_extractor, "load_dotenv", Mock())
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.delenv(missing)

    with pytest.raises(ValueError, match="LLM_API_KEY and LLM_MODEL"):
        llm_extractor.extract(path)


def test_extract_rejects_unsupported_document_type(tmp_path):
    path = tmp_path / "receipt.txt"
    path.write_text("not a supported document", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported document type"):
        llm_extractor.extract(path)


def test_extract_retries_rate_limits_at_most_three_times(
    monkeypatch, tmp_path
):
    path = tmp_path / "receipt.pdf"
    path.write_bytes(b"pdf data")
    expected = Document(total=42)
    client = Mock()
    client.models.generate_content.side_effect = [
        errors.APIError(429, {"message": "rate limited"}),
        errors.APIError(429, {"message": "rate limited"}),
        SimpleNamespace(parsed=expected, text=None),
    ]
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_extractor.genai, "Client", Mock(return_value=client))
    sleep = Mock()
    monkeypatch.setattr(llm_extractor.time, "sleep", sleep)

    assert llm_extractor.extract(path) == expected
    assert client.models.generate_content.call_count == 3
    assert sleep.call_count == 2


def test_extract_does_not_retry_non_rate_limit_api_errors(monkeypatch, tmp_path):
    path = tmp_path / "receipt.pdf"
    path.write_bytes(b"pdf data")
    client = Mock()
    error = errors.APIError(500, {"message": "server error"})
    client.models.generate_content.side_effect = error
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_extractor.genai, "Client", Mock(return_value=client))
    sleep = Mock()
    monkeypatch.setattr(llm_extractor.time, "sleep", sleep)

    with pytest.raises(errors.APIError):
        llm_extractor.extract(path)

    assert client.models.generate_content.call_count == 1
    sleep.assert_not_called()


def test_extract_raises_after_three_rate_limit_errors(monkeypatch, tmp_path):
    path = tmp_path / "receipt.pdf"
    path.write_bytes(b"pdf data")
    client = Mock()
    error = errors.APIError(429, {"message": "rate limited"})
    client.models.generate_content.side_effect = error
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_extractor.genai, "Client", Mock(return_value=client))
    sleep = Mock()
    monkeypatch.setattr(llm_extractor.time, "sleep", sleep)

    with pytest.raises(errors.APIError):
        llm_extractor.extract(path)

    assert client.models.generate_content.call_count == 3
    assert sleep.call_count == 2
