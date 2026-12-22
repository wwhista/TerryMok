"""Aggregate paired development errors without retaining texts or row identities."""

from numbers import Integral

import numpy as np
from sklearn.metrics import accuracy_score, f1_score

LENGTH_BINS = (("1-20", 1, 20), ("21-100", 21, 100),
               ("101-300", 101, 300), ("301+", 301, None))


def compare_errors(texts, truth, reference, candidate, labels):
    """Use fixed whitespace-length bins and all declared classes for macro-F1."""
    if (isinstance(texts, (str, bytes)) or not len(texts)
            or any(not isinstance(text, str) or not text.split() for text in texts)):
        raise ValueError("A nonempty batch of nonblank texts is required")
    if (len(labels) < 2 or any(not isinstance(label, str) or not label.strip() for label in labels)
            or len(set(labels)) != len(labels)):
        raise ValueError("Unique nonempty class names are required")
    arrays = []
    for values in (truth, reference, candidate):
        if (len(values) != len(texts) or any(isinstance(value, (bool, np.bool_))
                or not isinstance(value, Integral) or not 0 <= value < len(labels) for value in values)):
            raise ValueError("Aligned integer class IDs are required")
        arrays.append(np.asarray(values, dtype=int))
    actual, ref, cand = arrays
    ref_correct, cand_correct = ref == actual, cand == actual
    class_ids = list(range(len(labels)))

    def paired(mask):
        rescued = int((mask & ~ref_correct & cand_correct).sum())
        regressed = int((mask & ref_correct & ~cand_correct).sum())
        return {"both_correct": int((mask & ref_correct & cand_correct).sum()),
            "reference_only_correct": regressed, "candidate_only_correct": rescued,
            "both_wrong": int((mask & ~ref_correct & ~cand_correct).sum()),
            "prediction_disagreements": int((mask & (ref != cand)).sum()),
            "net_correct_gain": rescued - regressed}

    def scores(mask, predicted):
        if not mask.any():
            return {"macro_f1": None, "accuracy": None}
        return {"macro_f1": float(f1_score(actual[mask], predicted[mask], labels=class_ids,
                                           average="macro", zero_division=0)),
            "accuracy": float(accuracy_score(actual[mask], predicted[mask]))}

    def summary(mask):
        return {"support": int(mask.sum()), "paired_outcomes": paired(mask),
            "reference": scores(mask, ref), "candidate": scores(mask, cand)}

    def one_vs_rest(class_id, predicted):
        positive, predicted_positive = actual == class_id, predicted == class_id
        tp = int((positive & predicted_positive).sum())
        fp = int((~positive & predicted_positive).sum())
        fn = int((positive & ~predicted_positive).sum())
        return {"true_positive": tp, "false_positive": fp, "false_negative": fn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}

    lengths = np.asarray([len(text.split()) for text in texts])
    by_length = []
    for name, lower, upper in LENGTH_BINS:
        mask = lengths >= lower
        if upper is not None:
            mask &= lengths <= upper
        by_length.append({"bin": name, "min_words": lower, "max_words": upper, **summary(mask)})
    return {"protocol_version": 1, "reference": "char", "candidate": "word_char",
        "length_measure": "len(text.split())", "macro_f1_class_ids": class_ids,
        "overall": summary(np.ones(len(texts), dtype=bool)), "by_length": by_length,
        "by_class": [{"label": label, "support": int((actual == i).sum()),
            "paired_outcomes": paired(actual == i),
            "reference": one_vs_rest(i, ref), "candidate": one_vs_rest(i, cand)}
            for i, label in enumerate(labels)],
        "limitations": "Reused development validation; descriptive slices, not independent evidence or causal explanations. "
            "Length bins were fixed before this run, not chosen from observed errors. "
            "Length macro-F1 uses every declared class with zero_division=0; missing classes can depress it. "
            "Empty length bins have null metrics. Undefined class precision/recall/F1 is null. "
            "Per-class paired outcomes use true-class rows; one-vs-rest false positives include all other rows. "
            "Both-wrong predictions can disagree. Small slices are unstable; no significance claim. "
            "No raw text, row IDs, vocabulary, per-row lengths or predictions are exported."}
