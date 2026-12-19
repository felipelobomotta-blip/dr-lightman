"""Second corpus is strictly out of domain. Use only the two language heads there."""
import json
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from trial_packets import ordered
from box_claims import examples
from claim_style import extract_psycholinguistic
from paired import evaluate, parse_scores


def compare(work, cache, df, texts, y, groups, role, lightman):
    trials = parse_scores(json.loads((work / "trials.json").read_text()), 120)
    positions = {x["blind_id"]: i for i, x in enumerate(ordered(cache))}
    ref = trials[[positions[k] for k in df.blind_id]]
    report = {"trials": evaluate(y, groups, lightman, ref)}
    mixed = [g for g in np.unique(groups) if len(np.unique(y[groups == g])) == 2]
    mask = np.isin(groups, mixed)
    report["mixed_cases"] = evaluate(y[mask], groups[mask], lightman[mask], ref[mask])
    transcript = parse_scores(json.loads((work / "text.json").read_text()), 120)
    control = evaluate(y, groups, transcript[[positions[k] for k in df.blind_id]], ref)
    report["transcript_control"] = {
        "astra_text": control["lightman"],
        "multimodal_vs_text": control["paired"]["astra_vs_lightman"],
    }
    pools = []
    for g, r in sorted(set(zip(groups, role))):
        keep = (groups == g) & (role == r)
        if len(np.unique(y[keep])) == 2:
            pools.append(keep)
    from sklearn.metrics import roc_auc_score

    report["case_role_auc"] = {
        "cells": len(pools),
        "clips": int(sum(mask.sum() for mask in pools)),
        **{
            key: round(
                float(np.mean([roc_auc_score(y[m], score[m]) for m in pools])), 4
            )
            for key, score in {
                "lightman": lightman,
                "astra": ref,
                "fusion": 0.72 * lightman + 0.28 * ref,
                "astra_text": transcript[[positions[k] for k in df.blind_id]],
            }.items()
        },
    }
    data = examples(work / "box.zip", labeled=True)
    game = parse_scores(json.loads((work / "box.json").read_text()), len(data))
    style = df.filter(regex="^txt_")
    test = np.array(
        [
            [feat[k] for k in style]
            for feat in (
                extract_psycholinguistic(r["text"], r["seconds"]) for r in data
            )
        ]
    )
    clf = make_pipeline(
        SimpleImputer(strategy="median", keep_empty_features=True),
        StandardScaler(),
        LogisticRegression(C=0.1, class_weight="balanced", max_iter=1500),
    )
    ps = clf.fit(style.to_numpy(float), y).predict_proba(test)[:, 1]
    vec = TfidfVectorizer(
        ngram_range=(1, 2), min_df=3, max_features=400, sublinear_tf=True
    )
    model = LogisticRegression(C=0.5, class_weight="balanced", max_iter=1500)
    model.fit(vec.fit_transform(texts), y)
    matrix = vec.transform([r["text"] for r in data])
    pt = model.predict_proba(matrix)[:, 1]
    lp = 0.30 * ps + 0.70 * pt
    truth = np.array([r["y"] for r in data])
    idx = np.arange(len(data))
    pure = np.array([r["pure"] for r in data])
    report["box"] = evaluate(truth, idx, lp, game)
    report["box"]["zero_vocabulary"] = int(sum(matrix.getnnz(axis=1) == 0))
    report["box_unmixed"] = evaluate(truth[pure], idx[pure], lp[pure], game[pure])
    (work / "comparison.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
