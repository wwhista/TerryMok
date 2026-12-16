"""Train-fold feature pipelines; only SVD output and seven statistics are dense."""

import string
from numbers import Integral

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from terrymok.data import RANDOM_STATE

STATISTIC_NAMES = (
    "character_count", "word_count", "mean_word_length", "unique_word_fraction",
    "digit_fraction", "uppercase_letter_fraction", "punctuation_count",
)


def text_statistics(texts) -> np.ndarray:
    """Use whitespace tokens, Unicode digit/letter tests and ASCII punctuation.

    Unique tokens are casefolded. Digits divide by characters; uppercase letters
    divide by letters. Empty denominators give zero. This function learns nothing.
    """
    if isinstance(texts, (str, bytes)):
        raise TypeError("Expected a batch of strings, not one string")
    rows = []
    for text in texts:
        if not isinstance(text, str):
            raise TypeError("Every text must be a string")
        words = text.split()
        characters, word_count = len(text), len(words)
        letters = [character for character in text if character.isalpha()]
        rows.append([
            characters,
            word_count,
            sum(map(len, words)) / word_count if word_count else 0,
            len({word.casefold() for word in words}) / word_count if word_count else 0,
            sum(character.isdigit() for character in text) / characters if characters else 0,
            sum(character.isupper() for character in letters) / len(letters) if letters else 0,
            sum(character in string.punctuation for character in text),
        ])
    return np.asarray(rows, dtype=np.float64).reshape(-1, len(STATISTIC_NAMES))


def statistic_names(transformer, input_features):
    """Feature-name callback used by sklearn's stateless FunctionTransformer."""
    return np.asarray(STATISTIC_NAMES, dtype=object)


class CompactSVD(TruncatedSVD):
    """Reject ranks a training fold cannot support instead of silently shrinking."""

    def fit_transform(self, X, y=None):
        if (isinstance(self.n_components, bool) or not isinstance(self.n_components, Integral)
                or not 1 <= self.n_components < min(X.shape)):
            raise ValueError("SVD components must be positive and smaller than both training-fold dimensions")
        return super().fit_transform(X, y)


def build_features(kind="word", *, include_statistics=False, svd_components=None,
                   random_state=RANDOM_STATE):
    """Compose word/character TF-IDF, optional SVD, and optional scaled statistics.

    Fit this transformer inside the estimator Pipeline in every training fold.
    Sparse TF-IDF is never converted wholesale to a dense matrix. SVD may produce
    negative values, as may centered statistics; neither is an input for NB.
    """
    if kind not in {"word", "char", "word_char"}:
        raise ValueError("Feature kind must be word, char or word_char")
    word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    character = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
    vectorizer = {
        "word": word,
        "char": character,
        "word_char": FeatureUnion([("word", word), ("char", character)]),
    }[kind]
    steps = [("tfidf", vectorizer)]
    if svd_components is not None:
        steps.append(("svd", CompactSVD(n_components=svd_components, random_state=random_state)))
    text = Pipeline(steps)
    if not include_statistics:
        return text
    statistics = Pipeline([
        ("extract", FunctionTransformer(text_statistics, feature_names_out=statistic_names)),
        ("scale", StandardScaler()),
    ])
    return FeatureUnion([("text", text), ("statistics", statistics)])
