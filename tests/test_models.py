"""Every preserved candidate must fit, avoid vocabulary leakage and serialize."""

import io

import joblib
import pytest

from terrymok.models import candidates


@pytest.mark.parametrize("name", [
    "majority", "word_lr_C0.5", "word_lr_C1.0", "word_lr_C2.0",
    "word_svm_C1.0", "char_wb_svm_C1.0",
])
def test_preserved_candidates_fit_and_round_trip_without_learning_validation(name):
    texts = ["graphics image rendering", "graphics pixels image",
             "windows driver error", "windows software driver",
             "motherboard processor hardware", "processor motherboard repair",
             "macintosh memory upgrade", "macintosh memory disk"]
    targets = [0, 0, 1, 1, 2, 2, 3, 3]
    model = candidates()[name].fit(texts, targets)
    queries = ["graphics rendering", "macintosh memory", "zzzzzz"]
    vocabulary_before = None if name == "majority" else dict(model.named_steps["tfidf"].vocabulary_)
    predictions = model.predict(queries).tolist()
    assert len(predictions) == len(queries)
    assert set(predictions).issubset({0, 1, 2, 3})
    if name != "majority":
        vocabulary = model.named_steps["tfidf"].vocabulary_
        assert vocabulary == vocabulary_before
        assert "zzzzzz" not in vocabulary
        assert "zzz" not in vocabulary
    buffer = io.BytesIO()
    joblib.dump(model, buffer)
    buffer.seek(0)
    assert joblib.load(buffer).predict(queries).tolist() == predictions
