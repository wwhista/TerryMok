"""Factories for the existing unfitted baselines; model selection lives elsewhere."""

from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from terrymok.data import RANDOM_STATE
from terrymok.features import build_features


def build_pipeline(C=1.0) -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
        ("classifier", LogisticRegression(C=C, max_iter=1000, random_state=RANDOM_STATE)),
    ])


def candidates():
    """Preserve v1 candidate names, order and parameters for comparable results."""
    models = {"majority": DummyClassifier(strategy="most_frequent")}
    for strength in (0.5, 1.0, 2.0):
        models[f"word_lr_C{strength}"] = build_pipeline(C=strength)
    for analyzer, ngrams in [("word", (1, 2)), ("char_wb", (3, 5))]:
        models[f"{analyzer}_svm_C1.0"] = Pipeline([
            ("tfidf", TfidfVectorizer(analyzer=analyzer, ngram_range=ngrams, sublinear_tf=True)),
            ("classifier", LinearSVC(C=1.0, random_state=RANDOM_STATE, max_iter=5000)),
        ])
    return models


def cv_candidates(random_state=RANDOM_STATE):
    """Fixed first CV comparison, separate from the historical serving factories."""
    models = {"majority": DummyClassifier(strategy="most_frequent")}
    for name, kind, classifier in [
        ("word_nb", "word", MultinomialNB(alpha=1.0)),
        ("word_lr", "word", LogisticRegression(C=1.0, max_iter=1000, random_state=random_state)),
        ("word_svm", "word", LinearSVC(C=1.0, max_iter=5000, random_state=random_state)),
        ("char_svm", "char", LinearSVC(C=1.0, max_iter=5000, random_state=random_state)),
    ]:
        models[name] = Pipeline([
            ("features", build_features(kind, random_state=random_state)),
            ("classifier", classifier),
        ])
    return models
