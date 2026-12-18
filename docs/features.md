# Feature pipelines

`terrymok.features.build_features` returns an unfitted sklearn Pipeline or
FeatureUnion. It supports `kind="word"`, `"char"` or `"word_char"`, optional
`include_statistics=True`, and optional `svd_components=N`. The current serving
model and six historical candidate factories are unchanged. Word/character branches
are used by the [fixed five-fold comparison](cross-validation.md). The
[feature-ablation protocol](feature-ablation.md) compares union/statistical/SVD
compositions with a fixed budget and matched-fold differences.

## Definitions

| Feature | Definition |
| --- | --- |
| Character count | Python string length, including whitespace |
| Word count | Number of whitespace-separated tokens |
| Mean word length | Token lengths, including attached punctuation, divided by token count |
| Unique word fraction | Number of distinct casefolded tokens divided by token count |
| Digit fraction | Unicode `isdigit` count divided by character count |
| Uppercase letter fraction | Uppercase Unicode letters divided by Unicode letter count |
| Punctuation count | Characters in Python `string.punctuation` (ASCII punctuation) |

Undefined fractions/means are zero. Whitespace-only text still has a character
count. Punctuation-only tokens count as words under this simple definition;
these statistics do not establish semantic informativeness. Unicode punctuation
outside the ASCII set is not counted. `text_statistics` is stateless and returns
seven float64 columns in `STATISTIC_NAMES` order.

The defaults are word 1–2 grams and `char_wb` 3–5 grams. Both use
sublinear TF and the existing vectorizer defaults. Their union concatenates
features without learned weighting. Statistics use StandardScaler in their own
branch. Vocabulary/IDF, scaling and SVD must all fit only on a training fold.
Combining branches or adding statistics is a hypothesis, not an improvement.
The [bounded linear search](linear-search.md) overrides n-gram ranges through
Pipeline parameters inside each training fold; it does not fit a shared vocabulary.

## Use inside a complete model Pipeline

```python
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from terrymok.features import build_features

model = Pipeline([
    ("features", build_features("word_char", include_statistics=True)),
    ("classifier", LogisticRegression(random_state=42, max_iter=1000)),
])
# Pass this unfitted model to training-only CV; do not fit features before CV.
```

Without SVD, TF-IDF and its statistical union remain sparse. With
`svd_components=N`, TruncatedSVD operates directly on sparse TF-IDF and produces
only N dense columns; adding statistics gives N+7 dense columns. No whole TF-IDF
matrix is densified. `CompactSVD` rejects a component count that is not a positive
integer smaller than both the current training fold's row and vocabulary counts.
It does not silently change a configuration on small folds. Seed 42 is the default.

SVD values and centered statistics can be negative. Use plain nonnegative TF-IDF
for MultinomialNB, not those branches. SVD columns are latent components rather
than individual words; they are not direct word-level explanations. Serialized
size, memory, prediction time and quality still require actual experiments.

## Checks and remaining work

Run `python -m pytest tests/test_features.py -q`. Tiny offline fixtures check
definitions/Unicode/empty input, sparse versus bounded dense outputs, cloning and
joblib round trips, finite values, and vocabulary/IDF/scaler/SVD isolation during
CV. The fixture uses two folds because it has eight rows; it is distinct from the
explicit five-fold corpus command. The tests do not download data or publish
corpus-quality metrics.

Train/validation EDA with pandas/matplotlib and an executed Jupyter notebook remains
the next step. Do not design cleanup/features using the historical test or claim
that the new features improved its results without a declared experiment protocol.
