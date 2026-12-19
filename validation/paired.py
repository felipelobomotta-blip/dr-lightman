"""Paired evaluation. All scores must be fixed before reading the labels."""
import numpy as np


def parse_scores(values, n):
    if (
        type(values) is not list
        or len(values) != n
        or any(type(x) is not int or not 0 <= x <= 100 for x in values)
    ):
        raise ValueError("Expected one integer score in [0,100] per blinded example")
    return np.asarray(values) / 100


def evaluate(labels, groups, lm, astra):
    y, groups, lm, astra = map(np.asarray, (labels, groups, lm, astra))
    if (
        y.ndim != 1
        or set(y.tolist()) != {0, 1}
        or any(x.shape != y.shape for x in (groups, lm, astra))
    ):
        raise ValueError("Expected paired data with both classes")
    scores = np.stack([lm, astra, 0.72 * lm + 0.28 * astra])
    if not np.isfinite(scores).all() or scores.min() < 0 or scores.max() > 1:
        raise ValueError("Invalid score")
    positive = scores >= 0.5
    hit = positive == y
    ids = np.unique(groups)
    # Resample whole cases. Use the same draws for all methods.
    counts = np.array(
        [[(groups == g).sum(), *hit[:, groups == g].sum(axis=1)] for g in ids]
    )
    draws = np.random.default_rng(42).integers(len(ids), size=(10000, len(ids)))
    summed = counts[draws].sum(axis=1)
    accuracy = 100 * summed[:, 1:] / summed[:, :1]

    def ci(x):
        return np.percentile(x, [2.5, 97.5]).round(2).tolist()

    result = dict(
        n=len(y),
        groups=len(ids),
        positive=int(sum(y)),
        majority_correct=int(max(sum(y), len(y) - sum(y))),
    )
    for i, name in enumerate(("lightman", "astra", "fusion")):
        fp = int(positive[i, y == 0].sum())
        fn = int((~positive[i, y == 1]).sum())
        margin = scores[i, y == 1, None] - scores[i, y == 0]
        result[name] = dict(
            correct=int(hit[i].sum()),
            accuracy=round(float(100 * hit[i].mean()), 2),
            accuracy_ci95=ci(accuracy[:, i]),
            fp=fp,
            fn=fn,
            balanced=round(
                float(50 * (hit[i, y == 0].mean() + hit[i, y == 1].mean())), 2
            ),
            auc=round(float((margin > 0).mean() + 0.5 * (margin == 0).mean()), 4),
        )
    result["paired"] = {}
    for i, j, name in [
        (1, 0, "astra_vs_lightman"),
        (2, 0, "fusion_vs_lightman"),
        (2, 1, "fusion_vs_astra"),
    ]:
        result["paired"][name] = dict(
            gained=int(sum(hit[i] & ~hit[j])),
            lost=int(sum(~hit[i] & hit[j])),
            delta_pp_ci95=ci(accuracy[:, i] - accuracy[:, j]),
        )
    return result
