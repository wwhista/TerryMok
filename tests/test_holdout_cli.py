"""Frozen JSONL evaluation through a real subprocess, without network or study DB."""

import hashlib
import json
import subprocess
import sys

import joblib

from terrymok.models import build_pipeline


def test_frozen_jsonl_cli_provenance_privacy_and_existing_output(tmp_path):
    labels = ["graphics", "windows", "pc", "mac"]
    texts = ["graphics image rendering", "graphics pixels image",
             "windows driver error", "windows software driver",
             "motherboard processor hardware", "processor motherboard repair",
             "macintosh memory upgrade", "macintosh memory disk"]
    train = list(zip(texts, [0, 0, 1, 1, 2, 2, 3, 3]))
    model = build_pipeline().fit(texts, [y for _, y in train])
    model_path, reference, policy, source, output = [tmp_path / name for name in
        ["model.joblib", "prepared.joblib", "policy.json", "holdout.jsonl", "report.json"]]
    joblib.dump({"pipeline": model, "labels": labels}, model_path)
    joblib.dump({"labels": labels, "splits": {"train": train,
        "validation": [("reference validation", 0)], "test": [("reference test", 1)]}}, reference)
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    policy.write_text(json.dumps({"labels": labels, "model_sha256": digest(model_path),
        "prepared_data_sha256": digest(reference), "selected": {"threshold": 0},
        "score": "largest minus second-largest decision score",
        "rule": "gap >= threshold; null threshold means review all"}), encoding="utf-8")
    private_text = "private new graphics image\u2028rendering question"
    source.write_text(json.dumps({"text": private_text, "label": "graphics"},
                                 ensure_ascii=False) + "\n", encoding="utf-8")
    command = [sys.executable, "-m", "terrymok.holdout", "--input", str(source),
        "--model", str(model_path), "--reference", str(reference), "--policy", str(policy),
        "--output", str(output)]
    result = subprocess.run(command, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
    report_bytes = output.read_bytes()
    report = json.loads(report_bytes)
    assert report["holdout_sha256"] == digest(source)
    assert report["model_sha256"] == digest(model_path)
    assert report["policy_sha256"] == digest(policy)
    assert report["model"]["test_size"] == 1
    assert report["train_majority_baseline"]["test_size"] == 1
    assert set(labels).issubset(report["model"]["classification_report"])
    assert json.loads(result.stdout)["support"] == 1
    assert private_text.encode("utf-8") not in report_bytes + result.stdout + result.stderr

    repeated = subprocess.run(command, capture_output=True, timeout=30)
    assert repeated.returncode == 1
    assert output.read_bytes() == report_bytes
    assert private_text.encode("utf-8") not in repeated.stdout + repeated.stderr

    source.write_text('{"text":"private secret","text":"replacement"}\n', encoding="utf-8")
    malformed = subprocess.run(command, capture_output=True, timeout=30)
    assert malformed.returncode == 1
    assert output.read_bytes() == report_bytes
    assert b"private secret" not in malformed.stdout + malformed.stderr
