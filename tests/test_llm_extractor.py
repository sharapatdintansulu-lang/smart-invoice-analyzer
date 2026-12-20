from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock, call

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


def test_extract_calculates_missing_subtotal_from_total_and_vat(
    monkeypatch, tmp_path
):
    path = tmp_path / "receipt.pdf"
    path.write_bytes(b"pdf data")
    client = _client_with_response(
        SimpleNamespace(
            parsed=Document(total=10669, vat_amount=1471.59),
            text=None,
        )
    )
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_extractor.genai, "Client", Mock(return_value=client))

    result = llm_extractor.extract(path)

    assert result.subtotal == 9197.41


def test_extract_prompt_requests_legal_form_abbreviations_and_unquoted_names(
    monkeypatch, tmp_path
):
    path = tmp_path / "receipt.pdf"
    path.write_bytes(b"pdf data")
    client = _client_with_response(SimpleNamespace(parsed={}, text=None))
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_extractor.genai, "Client", Mock(return_value=client))

    llm_extractor.extract(path)

    prompt = " ".join(
        client.models.generate_content.call_args.kwargs["contents"][1].split()
    )
    assert '"Товарищество с ограниченной ответственностью" as "ТОО"' in prompt
    assert '"Индивидуальный предприниматель" as "ИП"' in prompt
    assert "Remove quotation marks from these names" in prompt
    assert "ТОО ЯБЛОКО БЬЮТИ МАРКЕТ KZ" in prompt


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


def test_extract_retries_503_twice_then_succeeds(monkeypatch, tmp_path):
    path = tmp_path / "receipt.pdf"
    path.write_bytes(b"pdf data")
    expected = Document(total=42)
    client = Mock()
    client.models.generate_content.side_effect = [
        errors.APIError(503, {"message": "unavailable"}),
        errors.APIError(503, {"message": "unavailable"}),
        SimpleNamespace(parsed=expected, text=None),
    ]
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_extractor.genai, "Client", Mock(return_value=client))
    sleep = Mock()
    monkeypatch.setattr(llm_extractor.time, "sleep", sleep)

    assert llm_extractor.extract(path) == expected

    assert client.models.generate_content.call_count == 3
    assert sleep.call_args_list == [call(2), call(4)]


def test_extract_retries_500_server_error(monkeypatch, tmp_path):
    path = tmp_path / "receipt.pdf"
    path.write_bytes(b"pdf data")
    expected = Document(total=42)
    client = Mock()
    client.models.generate_content.side_effect = [
        errors.APIError(500, {"message": "server error"}),
        SimpleNamespace(parsed=expected, text=None),
    ]
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_extractor.genai, "Client", Mock(return_value=client))
    sleep = Mock()
    monkeypatch.setattr(llm_extractor.time, "sleep", sleep)

    assert llm_extractor.extract(path) == expected

    assert client.models.generate_content.call_count == 2
    sleep.assert_called_once_with(2)


def test_extract_does_not_retry_non_retryable_api_errors(monkeypatch, tmp_path):
    path = tmp_path / "receipt.pdf"
    path.write_bytes(b"pdf data")
    client = Mock()
    error = errors.APIError(400, {"message": "bad request"})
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


def test_extract_raises_after_five_rate_limit_errors(monkeypatch, tmp_path):
    path = tmp_path / "receipt.pdf"
    path.write_bytes(b"pdf data")
    client = Mock()
    error = errors.APIError(429, {"message": "rate limited"})
    client.models.generate_content.side_effect = [error] * 5
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_extractor.genai, "Client", Mock(return_value=client))
    sleep = Mock()
    monkeypatch.setattr(llm_extractor.time, "sleep", sleep)

    with pytest.raises(errors.APIError):
        llm_extractor.extract(path)

    assert client.models.generate_content.call_count == 5
    assert sleep.call_args_list == [call(2), call(4), call(8), call(16)]
