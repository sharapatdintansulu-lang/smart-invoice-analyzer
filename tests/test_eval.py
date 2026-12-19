import json

import pytest

from eval.run_eval import (
    calculate_metrics,
    evaluate_injected_directory,
    evaluate_injected_file,
    format_metrics_table,
    is_present,
    load_document_pairs,
    _add_rates,
    values_equal,
)
from validate.models import Document


def test_is_present_treats_empty_strings_as_missing():
    assert is_present(None) is False
    assert is_present("  ") is False
    assert is_present(0) is True


def test_values_equal_normalizes_strings_and_tolerates_numeric_difference():
    assert values_equal(" Invoice-A ", "invoice-a")
    assert values_equal(10, 11)
    assert not values_equal(10, 11.01)


def test_add_rates_calculates_precision_recall_and_f1():
    assert _add_rates({"tp": 2, "fp": 1, "fn": 2}) == {
        "tp": 2,
        "fp": 1,
        "fn": 2,
        "precision": pytest.approx(2 / 3),
        "recall": pytest.approx(0.5),
        "f1": pytest.approx(4 / 7),
    }


def test_calculate_metrics_counts_wrong_values_as_false_positive_and_negative():
    gold = [Document(supplier_name="Acme", subtotal=100, total=110)]
    predictions = [Document(supplier_name="Other", subtotal=100.5)]

    metrics = calculate_metrics(gold, predictions)

    assert metrics["supplier_name"] == {
        "tp": 0,
        "fp": 1,
        "fn": 1,
        "precision": 0.0,
        "recall": 0.0,
        "f1": 0.0,
    }
    assert metrics["subtotal"]["tp"] == 1
    assert metrics["total"]["fn"] == 1
    assert metrics["overall"]["tp"] == 1
    assert metrics["overall"]["fp"] == 1
    assert metrics["overall"]["fn"] == 2


def test_calculate_metrics_rejects_unpaired_document_lists():
    with pytest.raises(ValueError, match="counts must match"):
        calculate_metrics([Document()], [])


def test_load_document_pairs_loads_matching_names(tmp_path):
    gold_dir = tmp_path / "gold"
    prediction_dir = tmp_path / "predictions"
    gold_dir.mkdir()
    prediction_dir.mkdir()
    (gold_dir / "one.json").write_text('{"supplier_name": "Acme"}', encoding="utf-8")
    (prediction_dir / "one.json").write_text(
        '{"supplier_name": "Acme"}', encoding="utf-8"
    )

    gold, predictions = load_document_pairs(gold_dir, prediction_dir)

    assert gold == [Document(supplier_name="Acme")]
    assert predictions == gold


def test_load_document_pairs_reports_missing_prediction(tmp_path):
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()
    (gold_dir / "one.json").write_text("{}", encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="Missing prediction"):
        load_document_pairs(gold_dir, tmp_path / "predictions")


def test_evaluate_injected_file_maps_expected_rule_names_to_validation_errors(tmp_path):
    path = tmp_path / "injected.json"
    path.write_text(
        json.dumps(
            {
                "document_date": "2026-03-15",
                "line_items": [{"amount": 1000}],
                "subtotal": 1000,
                "vat_amount": 100,
                "expected_errors": ["check_vat", "check_total"],
            }
        ),
        encoding="utf-8",
    )

    assert evaluate_injected_file(path) == (1, 2)


def test_evaluate_injected_file_rejects_unknown_rules(tmp_path):
    path = tmp_path / "injected.json"
    path.write_text(
        '{"expected_errors": ["not_a_rule"]}',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="unknown expected rule"):
        evaluate_injected_file(path)


def test_evaluate_injected_directory_aggregates_examples(tmp_path):
    (tmp_path / "one.json").write_text(
        '{"document_date": "2026-03-15", "subtotal": 1000, '
        '"vat_amount": 100, "expected_errors": ["check_vat"]}',
        encoding="utf-8",
    )
    (tmp_path / "two.json").write_text(
        '{"supplier_bin": "123", "expected_errors": ["check_bin"]}',
        encoding="utf-8",
    )

    assert evaluate_injected_directory(tmp_path) == (2, 2)


def test_format_metrics_table_includes_field_and_overall_rows():
    metrics = calculate_metrics(
        [Document(supplier_name="Acme")],
        [Document(supplier_name="Acme")],
    )

    table = format_metrics_table(metrics)

    assert "supplier_name" in table
    assert "overall" in table
    assert "Precision" in table
