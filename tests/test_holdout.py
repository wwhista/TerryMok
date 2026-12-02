import copy
import hashlib
import json

import joblib
import numpy as np
import pytest

from terrymok.holdout import evaluate_holdout, run, strict_json, validate_rows, wilson


@pytest.mark.parametrize("raw", [
    '{"text":"private","text":"replacement","label":"mac"}',
    '{"selected":{"threshold":1,"threshold":2}}',
    '{"label":"mac","l\\u0061bel":"windows"}',
    '{"threshold":NaN}', '{"threshold":Infinity}', '{"threshold":-Infinity}',
])
def test_ambiguous_json_rejected_without_echo(raw):
    with pytest.raises(ValueError) as error:
        strict_json(raw)
    assert "private" not in str(error.value)


def test_strict_json_preserves_valid_values():
    assert strict_json('{"selected":{"threshold":null},"labels":["mac"]}') == {
        "selected": {"threshold": None}, "labels": ["mac"]}


@pytest.mark.parametrize("bad_input", [True, False])
def test_invalid_json_stops_before_deserialization(tmp_path, monkeypatch, bad_input):
    source, model, data, policy, output = [tmp_path / name for name in
                                          ("rows", "model", "data", "policy", "output")]
    source.write_text('{"text":"a","text":"b"}' if bad_input else
                      '{"text":"new","label":"mac"}')
    policy.write_text('{}' if bad_input else '{"selected":{"threshold":NaN}}')
    model.write_bytes(b"not deserialized")
    data.write_bytes(b"not deserialized")
    def forbidden_load(*args):
        pytest.fail("Invalid JSON reached model deserialization")
    monkeypatch.setattr(joblib, "load", forbidden_load)
    with pytest.raises(ValueError):
        run(source, model, data, policy, output)
    assert not output.exists()


class FrozenModel:
    classes_ = np.arange(3)

    def decision_function(self, texts):
        return np.array([[3, 1, 0], [0, 2, 1], [0, 0, 4]])[:len(texts)]

    def predict(self, texts):
        return self.decision_function(texts).argmax(axis=1)


@pytest.fixture
def inputs():
    labels = ["graphics", "windows", "mac"]
    artifact = {"labels": labels, "pipeline": FrozenModel()}
    prepared = {"labels": labels, "splits": {
        "train": [("old graphics", 0), ("other graphics", 0), ("old mac", 2)],
        "validation": [("old windows", 1)], "test": [("historical test", 2)]}}
    policy = {"labels": labels, "model_sha256": "model", "prepared_data_sha256": "data",
              "selected": {"threshold": 2},
              "score": "largest minus second-largest decision score",
              "rule": "gap >= threshold; null threshold means review all"}
    records = [{"text": "new first", "label": "graphics"},
               {"text": "new second", "label": "mac"},
               {"text": "new third", "label": "graphics"}]
    return artifact, prepared, policy, records


def test_fixed_policy_metrics_and_train_only_baseline(inputs):
    report = evaluate_holdout(*inputs, "model", "data")
    assert report["routing"]["accepted"] == 2  # Includes equality at threshold.
    assert report["routing"]["accepted_accuracy"] == 0.5
    assert report["routing"]["accepted_errors"] == 1
    assert report["model"]["accuracy"] == pytest.approx(1 / 3)
    assert report["train_majority_baseline"]["accuracy"] == pytest.approx(2 / 3)
    assert report["routing_by_true_class"]["windows"]["coverage"] is None
    assert report["routing_by_true_class"]["mac"]["accepted_accuracy"] is None
    assert report["routing"]["accepted_accuracy_wilson_95"] == pytest.approx([0.0945312, 0.9054688])


def test_review_all_has_no_accuracy(inputs):
    inputs[2]["selected"]["threshold"] = None
    routing = evaluate_holdout(*inputs, "model", "data")["routing"]
    assert routing["accepted"] == 0
    assert routing["accepted_accuracy"] is None
    assert routing["accepted_accuracy_wilson_95"] is None
    assert wilson(0, 0) is None
    assert wilson(0, 5)[0] == pytest.approx(0)
    assert wilson(5, 5)[1] == pytest.approx(1)


@pytest.mark.parametrize("text", [" OLD   GRAPHICS ", "old windows", "historical test"])
def test_every_reference_split_is_checked(inputs, text):
    inputs[3][0]["text"] = text
    with pytest.raises(ValueError, match="overlap"):
        evaluate_holdout(*inputs, "model", "data")


@pytest.mark.parametrize("records", [[], [{"text": " ", "label": "mac"}],
    [{"text": "new", "label": 0}], [{"text": "new", "label": "unknown"}],
    [{"text": "new", "label": "mac", "secret": "extra"}],
    [{"text": "new", "label": "mac"}, {"text": "NEW", "label": "windows"}]])
def test_bad_records_rejected(inputs, records):
    with pytest.raises(ValueError):
        validate_rows(records, inputs[0]["labels"], inputs[1]["splits"])


@pytest.mark.parametrize("field,value", [("model_sha256", "wrong"),
    ("prepared_data_sha256", "wrong"), ("score", "probability"), ("rule", "gap > threshold"),
    ("selected", {"threshold": float("nan")}), ("selected", {"threshold": True}),
    ("selected", {"threshold": -1})])
def test_contract_mismatch_rejected(inputs, field, value):
    inputs[2][field] = value
    with pytest.raises(ValueError, match="contract"):
        evaluate_holdout(*inputs, "model", "data")


def test_file_evaluation_provenance_privacy_and_no_overwrite(inputs, tmp_path):
    artifact, prepared, policy, records = copy.deepcopy(inputs)
    model, data, config, source, output = [tmp_path / name for name in
                                         ("model.joblib", "data.joblib", "policy.json", "holdout.jsonl", "report.json")]
    joblib.dump(artifact, model)
    joblib.dump(prepared, data)
    policy["model_sha256"] = hashlib.sha256(model.read_bytes()).hexdigest()
    policy["prepared_data_sha256"] = hashlib.sha256(data.read_bytes()).hexdigest()
    config.write_text(json.dumps(policy))
    source.write_text("\n".join(json.dumps(row) for row in records))
    report = run(source, model, data, config, output)
    assert report["holdout_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    saved = output.read_text()
    assert json.loads(saved) == report
    assert all(row["text"] not in saved for row in records)
    with pytest.raises(FileExistsError):
        run(source, model, data, config, output)
    assert output.read_text() == saved
    with pytest.raises(ValueError, match="overwrite"):
        run(source, model, data, config, source)
