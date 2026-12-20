import json
from importlib import import_module
from unittest.mock import Mock, call

from validate.models import Document

runner = import_module("extract.run_extraction")


def test_run_extraction_skips_existing_saves_results_and_continues_after_failure(
    monkeypatch, tmp_path, caplog, capsys
):
    documents_dir = tmp_path / "documents"
    predictions_dir = tmp_path / "predictions"
    documents_dir.mkdir()
    predictions_dir.mkdir()
    (documents_dir / "already.pdf").write_bytes(b"already processed")
    (documents_dir / "failed.jpg").write_bytes(b"will fail")
    (documents_dir / "saved.png").write_bytes(b"will save")
    (documents_dir / "ignored.txt").write_text("not supported", encoding="utf-8")
    (predictions_dir / "already.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(runner, "DOCUMENTS_DIR", documents_dir)
    monkeypatch.setattr(runner, "PREDICTIONS_DIR", predictions_dir)
    mocked_extract = Mock(
        side_effect=[RuntimeError("temporary API failure"), Document(total=42)]
    )
    monkeypatch.setattr(runner, "extract", mocked_extract)
    sleep = Mock()
    monkeypatch.setattr(runner.time, "sleep", sleep)

    summary = runner.run_extraction()

    assert summary == {"saved": 1, "skipped": 1, "failed": 1}
    assert [call.args[0].name for call in mocked_extract.call_args_list] == [
        "failed.jpg",
        "saved.png",
    ]
    assert json.loads((predictions_dir / "saved.json").read_text()) == {
        "supplier_name": None,
        "supplier_bin": None,
        "buyer_name": None,
        "buyer_bin": None,
        "document_number": None,
        "document_date": None,
        "currency": None,
        "line_items": [],
        "subtotal": None,
        "vat_rate": None,
        "vat_amount": None,
        "total": 42.0,
    }
    assert sleep.call_args_list == [call(5)]
    assert "Failed to extract failed.jpg (RuntimeError): temporary API failure" in caplog.text
    output = capsys.readouterr().out
    assert "[1/3] Skipped already.pdf" in output
    assert "[2/3] Extracting failed.jpg" in output
    assert "[3/3] Saved saved.json" in output
    assert "Summary: 3 files; 1 saved, 1 skipped, 1 failed." in output
