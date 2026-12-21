"""Evaluate invoice extraction fields and injected validation errors."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / "eval"
INJECTED_DIR = ROOT / "tests" / "fixtures" / "injected"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from validate.models import Document
from validate.rules import validate_document

FIELDS = (
    "supplier_name",
    "supplier_bin",
    "document_number",
    "document_date",
    "subtotal",
    "vat_amount",
    "total",
)

RULE_ERRORS = {
    "check_total": ("Line item amount does not match subtotal or total",),
    "check_vat": ("VAT amount does not match the applicable VAT rate",),
    "check_date": (
        "Document date is missing",
        "Document date is in the future",
        "Document date is older than 5 years",
    ),
    "check_duplicate": ("Duplicate document",),
    "check_bin": (
        "BIN/IIN must contain exactly 12 digits",
        "Invalid BIN/IIN check digit",
    ),
}


def is_present(value: Any) -> bool:
    """Return whether a scalar field contains a value."""
    return value is not None and (not isinstance(value, str) or bool(value.strip()))


def values_equal(gold: Any, prediction: Any) -> bool:
    """Compare strings without case or surrounding-whitespace sensitivity."""
    if isinstance(gold, str) and isinstance(prediction, str):
        return gold.strip().casefold() == prediction.strip().casefold()
    if isinstance(gold, (int, float)) and isinstance(prediction, (int, float)):
        return abs(gold - prediction) <= 1
    return gold == prediction


def calculate_metrics(
    gold_documents: list[Document],
    predictions: list[Document],
) -> dict[str, dict[str, int | float]]:
    """Calculate per-field and micro-averaged precision, recall, and F1."""
    if len(gold_documents) != len(predictions):
        raise ValueError("Gold and prediction document counts must match")

    counts = {field: {"tp": 0, "fp": 0, "fn": 0} for field in FIELDS}
    for gold_doc, prediction_doc in zip(gold_documents, predictions):
        for field in FIELDS:
            gold_value = getattr(gold_doc, field)
            predicted_value = getattr(prediction_doc, field)
            gold_present = is_present(gold_value)
            prediction_present = is_present(predicted_value)
            equal = (
                gold_present
                and prediction_present
                and values_equal(gold_value, predicted_value)
            )

            if equal:
                counts[field]["tp"] += 1
            else:
                if prediction_present:
                    counts[field]["fp"] += 1
                if gold_present:
                    counts[field]["fn"] += 1

    result = {field: _add_rates(field_counts) for field, field_counts in counts.items()}
    overall_counts = {
        key: sum(field_counts[key] for field_counts in counts.values())
        for key in ("tp", "fp", "fn")
    }
    result["overall"] = _add_rates(overall_counts)
    return result


def _add_rates(counts: dict[str, int]) -> dict[str, int | float]:
    """Add precision, recall, and F1 to TP/FP/FN counts."""
    tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {**counts, "precision": precision, "recall": recall, "f1": f1}


def load_document_pairs(
    gold_dir: Path,
    prediction_dir: Path,
    pattern: str = "*.json",
) -> tuple[list[Document], list[Document]]:
    """Load matching gold and prediction JSON files by filename."""
    gold_paths = sorted(gold_dir.glob(pattern))
    if not gold_paths:
        raise FileNotFoundError(
            f"No gold JSON files matching {pattern!r} found in {gold_dir}"
        )

    gold_documents = []
    predictions = []
    for gold_path in gold_paths:
        gold_documents.append(
            Document.model_validate_json(gold_path.read_text(encoding="utf-8"))
        )
        prediction_path = prediction_dir / gold_path.name
        if not prediction_path.is_file():
            print(
                f"Warning: Missing prediction file: {prediction_path}; "
                "counting it as empty.",
                file=sys.stderr,
            )
            predictions.append(Document())
            continue
        predictions.append(
            Document.model_validate_json(prediction_path.read_text(encoding="utf-8"))
        )
    return gold_documents, predictions


def evaluate_injected_file(path: Path) -> tuple[int, int]:
    """Count expected rule names detected in one injected example."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    expected_errors = payload.pop("expected_errors")
    if not isinstance(expected_errors, list) or not all(
        isinstance(rule, str) for rule in expected_errors
    ):
        raise ValueError(f"{path}: expected_errors must be a list of rule names")

    unknown_rules = set(expected_errors) - RULE_ERRORS.keys()
    if unknown_rules:
        raise ValueError(f"{path}: unknown expected rule names: {sorted(unknown_rules)}")

    document = Document.model_validate(payload)
    detected_messages = set(validate_document(document, []))
    detected = sum(
        any(message in detected_messages for message in RULE_ERRORS[rule])
        for rule in expected_errors
    )
    return detected, len(expected_errors)


def evaluate_injected_directory(injected_dir: Path) -> tuple[int, int]:
    """Aggregate detected and expected injected errors across JSON files."""
    paths = sorted(injected_dir.glob("*.json"))
    if not paths:
        raise FileNotFoundError(f"No injected JSON files found in {injected_dir}")
    totals = [evaluate_injected_file(path) for path in paths]
    return sum(found for found, _ in totals), sum(expected for _, expected in totals)


def evaluate_gold_false_alarms(
    gold_dir: Path,
    pattern: str = "*.json",
) -> tuple[int, int, dict[str, list[str]]]:
    """Return false-alarm count, document count, and fired rules by filename."""
    paths = sorted(gold_dir.glob(pattern))
    if not paths:
        raise FileNotFoundError(
            f"No gold JSON files matching {pattern!r} found in {gold_dir}"
        )

    previous_documents = []
    false_alarms = {}
    for path in paths:
        document = Document.model_validate_json(path.read_text(encoding="utf-8"))
        errors = validate_document(document, previous_documents)
        previous_documents.append(document)
        fired_rules = [
            rule
            for rule, messages in RULE_ERRORS.items()
            if any(message in errors for message in messages)
        ]
        if errors:
            false_alarms[path.name] = fired_rules

    return len(false_alarms), len(paths), false_alarms


def format_metrics_table(metrics: dict[str, dict[str, int | float]]) -> str:
    """Format field and overall metrics as a plain-text table."""
    headers = ("Field", "TP", "FP", "FN", "Precision", "Recall", "F1")
    rows = [
        [
            field,
            str(values["tp"]),
            str(values["fp"]),
            str(values["fn"]),
            f'{values["precision"]:.3f}',
            f'{values["recall"]:.3f}',
            f'{values["f1"]:.3f}',
        ]
        for field, values in metrics.items()
    ]
    widths = [
        max(len(header), *(len(row[index]) for row in rows))
        for index, header in enumerate(headers)
    ]
    line = "-+-".join("-" * width for width in widths)
    output = [" | ".join(header.ljust(widths[index]) for index, header in enumerate(headers)), line]
    output.extend(
        " | ".join(value.ljust(widths[index]) for index, value in enumerate(row))
        for row in rows
    )
    return "\n".join(output)


def format_comparison_table(
    system_metrics: dict[str, dict[str, dict[str, int | float]]],
) -> str:
    """Format overall precision, recall, and F1 for each prediction system."""
    headers = ("System", "Precision", "Recall", "F1")
    rows = [
        [
            system,
            f'{metrics["overall"]["precision"]:.3f}',
            f'{metrics["overall"]["recall"]:.3f}',
            f'{metrics["overall"]["f1"]:.3f}',
        ]
        for system, metrics in system_metrics.items()
    ]
    widths = [
        max(len(header), *(len(row[index]) for row in rows))
        for index, header in enumerate(headers)
    ]
    line = "-+-".join("-" * width for width in widths)
    output = [" | ".join(header.ljust(widths[index]) for index, header in enumerate(headers)), line]
    output.extend(
        " | ".join(value.ljust(widths[index]) for index, value in enumerate(row))
        for row in rows
    )
    return "\n".join(output)


def main(argv: list[str] | None = None) -> None:
    """Run extraction and injected-error evaluations using repository datasets."""
    eval_dir = EVAL_DIR
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gold",
        type=Path,
        default=eval_dir / "gold",
        metavar="FOLDER",
        help="folder containing gold JSON files",
    )
    parser.add_argument(
        "--pattern",
        default="*.json",
        metavar="GLOB",
        help="glob pattern selecting gold JSON files",
    )
    parser.add_argument(
        "--predictions",
        nargs="+",
        type=Path,
        default=[eval_dir / "predictions" / "llm"],
        metavar="FOLDER",
        help="one or more folders containing prediction JSON files",
    )
    args = parser.parse_args(argv)

    system_metrics = {}
    for prediction_dir in args.predictions:
        gold, predictions = load_document_pairs(
            args.gold, prediction_dir, args.pattern
        )
        metrics = calculate_metrics(gold, predictions)
        system_name = prediction_dir.name
        system_metrics[system_name] = metrics
        print(f"Extraction quality: {system_name}")
        print(format_metrics_table(metrics))

    print("\nSystem comparison")
    print(format_comparison_table(system_metrics))

    detected, expected = evaluate_injected_directory(INJECTED_DIR)
    share = detected / expected if expected else 0.0
    print(f"\nInjected errors detected: {detected}/{expected} ({share:.1%})")

    false_alarm_count, document_count, false_alarms = evaluate_gold_false_alarms(
        args.gold, args.pattern
    )
    false_alarm_rate = false_alarm_count / document_count
    print(
        f"\nGold validation false alarms: "
        f"{false_alarm_count}/{document_count} ({false_alarm_rate:.1%})"
    )
    if false_alarms:
        for filename, rules in false_alarms.items():
            print(f"  {filename}: {', '.join(rules)}")
    else:
        print("  Rules fired: none")


if __name__ == "__main__":
    main()
