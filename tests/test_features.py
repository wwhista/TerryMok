"""Definitions, sparse memory behavior, fold isolation and artifact round trips."""

import io

import joblib
import numpy as np
import pytest
from scipy import sparse
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline

from terrymok.features import STATISTIC_NAMES, build_features, text_statistics

TEXTS = [
    "graphics rendering pixels uniquealpha", "graphics images raster uniquebeta",
    "graphics shapes colors uniquegamma", "graphics screens drawing uniquedelta",
    "hardware processor memory uniqueepsilon", "hardware motherboard chip uniquezeta",
    "hardware disk connector uniqueeta", "hardware adapter cable uniquetheta",
]
TARGETS = [0, 0, 0, 0, 1, 1, 1, 1]


def test_statistics_have_exact_definitions_and_empty_denominators():
    rows = text_statistics(["AA aa 12!", "", " \t", "A²1_βΒ!", "!!!"])
    assert rows.shape == (5, 7)
    assert rows.dtype == np.float64
    assert np.isfinite(rows).all()
    np.testing.assert_allclose(rows[0], [9, 3, 7 / 3, 2 / 3, 2 / 9, 1 / 2, 1])
    np.testing.assert_array_equal(rows[1], np.zeros(7))
    np.testing.assert_array_equal(rows[2], [2, 0, 0, 0, 0, 0, 0])
    np.testing.assert_allclose(rows[3], [7, 1, 7, 1, 2 / 7, 2 / 3, 2])
    np.testing.assert_array_equal(rows[4], [3, 1, 3, 1, 0, 0, 3])
    assert text_statistics([]).shape == (0, 7)


@pytest.mark.parametrize("texts", ["one text", b"bytes", [123], [None]])
def test_statistics_reject_nontext_batches(texts):
    with pytest.raises(TypeError):
        text_statistics(texts)


@pytest.mark.parametrize("kind", ["word", "char", "word_char"])
@pytest.mark.parametrize("include_statistics", [False, True])
def test_full_tfidf_stays_sparse_and_union_has_named_columns(kind, include_statistics):
    features = build_features(kind, include_statistics=include_statistics)
    matrix = features.fit_transform(TEXTS, TARGETS)
    assert sparse.issparse(matrix)
    assert matrix.shape[0] == len(TEXTS)
    names = features.get_feature_names_out()
    assert len(names) == matrix.shape[1]
    if include_statistics:
        assert names[-7:].tolist() == ["statistics__" + name for name in STATISTIC_NAMES]
    else:
        assert matrix.min() >= 0  # Uncentered TF-IDF is suitable for MultinomialNB.
    if kind == "word_char":
        assert any("word__" in name for name in names)
        assert any("char__" in name for name in names)


@pytest.mark.parametrize("kind", ["word", "char", "word_char"])
@pytest.mark.parametrize("include_statistics", [False, True])
def test_only_compact_svd_and_statistics_are_dense(kind, include_statistics, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Full sparse TF-IDF was densified")

    monkeypatch.setattr(sparse.csr_matrix, "toarray", forbidden)
    monkeypatch.setattr(sparse.csc_matrix, "toarray", forbidden)
    monkeypatch.setattr(sparse.csr_matrix, "todense", forbidden)
    monkeypatch.setattr(sparse.csc_matrix, "todense", forbidden)
    features = build_features(kind, include_statistics=include_statistics, svd_components=2)
    matrix = features.fit_transform(TEXTS, TARGETS)
    assert isinstance(matrix, np.ndarray)
    assert matrix.shape == (len(TEXTS), 2 + (7 if include_statistics else 0))
    assert np.isfinite(matrix).all()
    assert features.transform(["a previously unseen message"]).shape == (1, matrix.shape[1])


@pytest.mark.parametrize("components", [0, -1, True, 1.5, 8, 1000])
def test_svd_rank_must_fit_the_actual_training_fold(components):
    features = build_features(svd_components=components)
    with pytest.raises(ValueError, match="training-fold dimensions"):
        features.fit(TEXTS, TARGETS)


def test_svd_rank_is_also_bounded_by_vocabulary_size():
    features = build_features(svd_components=2)
    with pytest.raises(ValueError, match="training-fold dimensions"):
        features.fit(["one", "one one", "one", "one one one"], [0, 0, 1, 1])


def test_cross_validation_keeps_vocabulary_scaler_and_svd_inside_each_fold():
    model = Pipeline([
        ("features", build_features(include_statistics=True, svd_components=2)),
        ("classifier", LogisticRegression(random_state=42, max_iter=1000)),
    ])
    folds = list(StratifiedKFold(n_splits=2, shuffle=True, random_state=42).split(TEXTS, TARGETS))
    result = cross_validate(model, TEXTS, TARGETS, cv=folds, return_estimator=True,
                            scoring="f1_macro", error_score="raise")
    assert len(result["estimator"]) == 2
    for (train, validation), fitted in zip(folds, result["estimator"]):
        union = fitted.named_steps["features"].named_transformers
        text = union["text"]
        vectorizer = text.named_steps["tfidf"]
        train_texts = [TEXTS[index] for index in train]
        expected = build_features(svd_components=2).fit(train_texts)
        assert vectorizer.vocabulary_ == expected.named_steps["tfidf"].vocabulary_
        np.testing.assert_allclose(vectorizer.idf_, expected.named_steps["tfidf"].idf_)
        np.testing.assert_allclose(text.named_steps["svd"].components_, expected.named_steps["svd"].components_)
        np.testing.assert_allclose(union["statistics"].named_steps["scale"].mean_,
                                   text_statistics(train_texts).mean(axis=0))
        for index in validation:
            assert TEXTS[index].split()[-1] not in vectorizer.vocabulary_
        assert vectorizer.vocabulary_ is not expected.named_steps["tfidf"].vocabulary_


def test_features_clone_serialize_and_predict_without_refitting():
    prototype = build_features("word_char", include_statistics=True, svd_components=2)
    first = clone(prototype).fit(TEXTS, TARGETS)
    second = clone(prototype).fit(TEXTS, TARGETS)
    queries = ["new graphics rendering", "previously unseen hardware memory"]
    np.testing.assert_allclose(first.transform(queries), second.transform(queries))
    buffer = io.BytesIO()
    joblib.dump(first, buffer)
    buffer.seek(0)
    restored = joblib.load(buffer)
    np.testing.assert_allclose(first.transform(queries), restored.transform(queries))
    np.testing.assert_array_equal(first.get_feature_names_out(), restored.get_feature_names_out())


def test_invalid_feature_kind_is_explicit():
    with pytest.raises(ValueError, match="kind"):
        build_features("unknown")
