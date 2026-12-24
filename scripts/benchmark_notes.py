"""Run from the repo root. Emit public benchmark results to stdout."""

import json
import platform
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import sklearn

from terrymok.notes import NoteSearch, passages

# Fixed public articles, in browsing order. Each target identifies the specific
# passage the reader needs, even when the query occurs elsewhere.
FILES = ("demo", "features", "holdout", "iteration-budget", "note-search",
         "finalist-validation", "development-errors")
CASES = (
    ("exact", "Running artifact", "demo", "Expand **Running artifact**"),
    ("exact", "2 MB", "note-search", "up to 2 MB"),
    ("exact", "NaN/Infinity", "holdout", "rejects duplicate JSON fields"),
    ("exact", "5496", "iteration-budget", "| 1 | 5000 | 5496 |"),
    ("keywords", "UTF-8 Markdown", "note-search", "Each result includes"),
    ("keywords", "SVD scaling vocabulary", "features", "StandardScaler in their own"),
    ("keywords", "duplicate labels JSON", "holdout", "rejects duplicate JSON fields"),
    ("keywords", "policy identity inspect", "demo", "Expand **Running artifact**"),
    ("typo", "lineear serch n-gram", "features", "overrides n-gram ranges"),
    ("typo", "cosnie similarty", "note-search", "cosine similarity"),
    ("typo", "annotate ambigous lables", "holdout", "second reviewer"),
    ("typo", "iterration limt", "iteration-budget", "5000 as its default"),
    ("symptom", "where did my search index go after closing the app", "note-search", "Closing the window"),
    ("symptom", "previous answer after editing the question", "demo", "older revision"),
    ("symptom", "what happens when no examples are accepted", "holdout", "Empty denominators"),
    ("symptom", "why do exclamation marks increase word count", "features", "Punctuation-only tokens"),
    ("absent", "restore deleted bluetooth pairing", None, None),
    ("absent", "reset printer ink counter", None, None),
    ("absent", "coffee grinder burr alignment", None, None),
    ("absent", "щётка стеклоочистителя", None, None),
)


def measured(function, *args):
    start = perf_counter_ns()
    result = function(*args)
    return result, (perf_counter_ns() - start) / 1e6


def baseline_index(paths):
    return [(part, part.text.casefold()) for path in paths
            for part in passages(path, path.read_text(encoding="utf-8-sig"))]


def main():
    paths = [Path("docs", name + ".md").resolve() for name in FILES]
    # Prime OS caches for both systems. Startup includes reading and splitting.
    for path in paths:
        path.read_bytes()
    literal, literal_ms = measured(baseline_index, paths)
    model, model_ms = measured(NoteSearch, paths)
    _, first_query_ms = measured(model.search, CASES[0][1])
    assert [p for p, _ in literal] == model.passages
    def phrase(query):
        needle = query.casefold()
        return [p for p, folded in literal if needle in folded][:5]

    def keywords(query):
        words = query.casefold().split()
        return [p for p, folded in literal if all(w in folded for w in words)][:5]

    methods = {"phrase": phrase, "all_words": keywords, "terrymok": model.search}
    rows = []
    times = {key: [] for key in methods}
    for kind, query, target, marker in CASES:
        wanted = [p for p in model.passages if p.path.stem == target and marker in p.text]
        if len(wanted) != int(target is not None):
            raise ValueError(f"Ambiguous or missing benchmark target for {query}")
        row = {"kind": kind, "query": query, "target": target,
               "line": wanted[0].line if wanted else None}
        for name, search in methods.items():
            hits = search(query)  # Warm up each query.
            rank = hits.index(wanted[0]) + 1 if wanted and wanted[0] in hits else None
            row[name] = {"rank": rank, "shown": len(hits)}
            for _ in range(25):
                _, elapsed = measured(search, query)
                times[name].append(elapsed)
        rows.append(row)
    print(json.dumps({"python": platform.python_version(), "sklearn": sklearn.__version__,
                      "platform": platform.system(), "passages": len(literal),
                      "setup_ms": {"literal": literal_ms, "terrymok": model_ms},
                      "first_similarity_query_including_index_ms": first_query_ms,
                      "median_query_ms": {k: median(v) for k, v in times.items()},
                      "queries": rows}, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
