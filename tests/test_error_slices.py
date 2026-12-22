"""Known paired outcomes, boundary coverage, missing slices and aggregate privacy."""

import json

import numpy as np
import pytest

from terrymok.error_slices import compare_errors


def example():
    lengths = [1, 20, 21, 100, 101, 300, 301, 302]
    texts = [" ".join([f"private-marker-{i}"] * n) for i, n in enumerate(lengths)]
    return (texts, [0, 0, 1, 1, 2, 2, 0, 1], [0, 1, 1, 0, 2, 0, 1, 2],
            [0, 0, 2, 1, 2, 1, 2, 1], ["graphics", "windows", "hardware"])


def test_hand_calculated_paired_counts_boundaries_and_class_denominators():
    report = compare_errors(*example())
    overall = report["overall"]
    assert overall["support"] == 8
    assert overall["paired_outcomes"] == {"both_correct": 2, "reference_only_correct": 1,
        "candidate_only_correct": 3, "both_wrong": 2, "prediction_disagreements": 6,
        "net_correct_gain": 2}
    assert overall["reference"]["accuracy"] == 3 / 8
    assert overall["candidate"]["accuracy"] == 5 / 8
    # Reference per-class F1: 1/3, 1/3, 1/2. Candidate: 4/5, 2/3, 2/5.
    assert overall["reference"]["macro_f1"] == pytest.approx((1/3 + 1/3 + 1/2) / 3)
    assert overall["candidate"]["macro_f1"] == pytest.approx((4/5 + 2/3 + 2/5) / 3)
    assert [row["bin"] for row in report["by_length"]] == ["1-20", "21-100", "101-300", "301+"]
    assert [row["support"] for row in report["by_length"]] == [2, 2, 2, 2]
    assert [row["paired_outcomes"]["net_correct_gain"] for row in report["by_length"]] == [1, 0, 0, 1]
    first = report["by_class"][0]
    assert first["support"] == 3
    assert first["reference"] == {"true_positive": 1, "false_positive": 2, "false_negative": 2,
        "precision": 1/3, "recall": 1/3, "f1": 1/3}
    assert first["candidate"] == {"true_positive": 2, "false_positive": 0, "false_negative": 1,
        "precision": 1.0, "recall": 2/3, "f1": 4/5}
    for group in (report["by_length"], report["by_class"]):
        assert sum(row["support"] for row in group) == overall["support"]
        for key in overall["paired_outcomes"]:
            assert sum(row["paired_outcomes"][key] for row in group) == overall["paired_outcomes"][key]
    serialized = json.dumps(report, allow_nan=False)
    assert "private-marker" not in serialized
    assert not any(key in serialized for key in ('"row_id"', '"texts"', '"predictions"'))


def test_empty_bins_and_absent_classes_are_explicit():
    report = compare_errors(["one\ttwo\nthree", "hello"], [0, 1], [0, 0], [0, 1], ["a", "b", "absent"])
    assert report["by_length"][0]["support"] == 2
    for row in report["by_length"][1:]:
        assert row["support"] == 0
        assert row["reference"] == row["candidate"] == {"macro_f1": None, "accuracy": None}
        assert not any(row["paired_outcomes"].values())
    assert report["overall"]["candidate"]["macro_f1"] == pytest.approx(2/3)
    absent = report["by_class"][2]
    assert absent["support"] == 0
    for model in ("reference", "candidate"):
        assert absent[model]["precision"] is absent[model]["recall"] is absent[model]["f1"] is None
    assert report["by_class"][1]["reference"]["precision"] is None
    assert report["by_class"][1]["reference"]["recall"] == 0


def test_row_order_does_not_change_aggregates_and_swapping_reverses_gain():
    texts, truth, reference, candidate, labels = example()
    first = compare_errors(texts, truth, reference, candidate, labels)
    order = [7, 3, 2, 1, 6, 4, 0, 5]
    shuffled = [[values[i] for i in order] for values in (texts, truth, reference, candidate)]
    assert compare_errors(*shuffled, labels) == first
    swapped = compare_errors(texts, truth, candidate, reference, labels)
    assert swapped["overall"]["paired_outcomes"]["net_correct_gain"] == -2
    assert swapped["overall"]["reference"] == first["overall"]["candidate"]


@pytest.mark.parametrize("position,value", [(0, []), (0, "single string"), (0, ["", "valid"]),
    (1, [0]), (1, [False, 1]), (2, [0.0, 1.0]), (2, [[0], [1]]), (3, [0, 2]),
    (3, [np.bool_(True), 0]), (4, ["same", "same"]), (4, ["valid", " "])])
def test_bad_inputs_are_rejected(position, value):
    args = [["first", "second"], [0, 1], [0, 0], [0, 1], ["a", "b"]]
    args[position] = value
    with pytest.raises(ValueError):
        compare_errors(*args)
