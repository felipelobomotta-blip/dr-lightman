"""Offline independent replay. Aggregate outputs only. No individual predictions exported."""
import hashlib, json, warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.linear_model import LogisticRegression
from sklearn.feature_selection import f_classif, SelectKBest
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import roc_auc_score, confusion_matrix
from sklearn.exceptions import ConvergenceWarning

import argparse, sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.vlm_fusion import DualViewHead, fuse_with_abstention

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "data", type=Path, help="Local corpus and matched extraction caches"
)
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--astra-dir", type=Path, help="Private blinded study directory")
args = parser.parse_args()
D = args.data.resolve()
E = D / "extracted_trials"
R = D / "real_life_trial/Real-life_Deception_Detection_2016"


def require(b, msg):
    if not b:
        raise ValueError(msg)


def keyed(rows):
    obj = {i["blind_id"]: i for i in rows}
    require(len(obj) == len(rows) == 120, "duplicate/incomplete rows")
    return obj


df = pd.read_csv(E / "lightman_trials_120.csv")
meta = keyed(json.loads((E / "trials_metadata.json").read_text(encoding="utf8")))
vlm = keyed(
    [
        json.loads(s)
        for s in (E / "vlm_qwen3_4b_results_v2.jsonl").read_text().splitlines()
        if s.strip()
    ]
)
require(
    len(df) == df.blind_id.nunique() == df["clip"].nunique() == 120, "non-unique CSV"
)
catalog = {}
for row in (R / "README.txt").read_text(encoding="latin1").splitlines():
    if row.startswith("| trial_"):
        name, role, _, src = [x.strip() for x in row.strip().strip("|").split("|")]
        catalog[name] = (
            role.split("/")[0].strip().lower(),
            " ".join(role.split("/")[-1].lower().split()),
            src.split("&")[0],
        )
roles = []
hashes = []
texts = []
sources = []
for row in df.itertuples():
    b = row.blind_id
    for item in (meta[b], vlm[b]):
        require(
            item["label"] == row.label
            and item["clip"] == row.clip
            and item["case"] == row.case,
            "bad join",
        )
    role, case, src = catalog[row.clip]
    require(case == row.case, "bad group")
    roles.append(role)
    sources.append(src)
    folder = "Deceptive" if row.label else "Truthful"
    hashes.append(
        hashlib.sha256((R / "Clips" / folder / row.clip).read_bytes()).hexdigest()
    )
    txt = (
        (R / "Transcription" / folder / (Path(row.clip).stem + ".txt"))
        .read_text(encoding="latin1")
        .strip()
    )
    require(txt == meta[b]["transcript"], "bad transcript")
    texts.append(txt)
require(len(set(hashes)) == 120, "duplicate media")
y = df.label.to_numpy(int)
groups = pd.factorize(df.case, sort=True)[0]
require(len(set(groups)) == 32, "case count")
role = np.array(roles)
X = {
    k: df.filter(regex=v).to_numpy(float)
    for k, v in [("face", "^(bs_|dyn_|vis_)"), ("audio", "^aud_"), ("style", "^txt_")]
}
axes = ["p_deceptive", "p_incongruent", "p_evasive", "p_tension"]
raw = np.array(
    [
        [vlm[b][side][k] for side in ["vlm_alone", "vlm_fusion"] for k in axes]
        for b in df.blind_id
    ]
)
require(np.isfinite(raw).all() and raw.min() >= 0 and raw.max() <= 1, "invalid axes")
X["dual"] = logit(np.clip(raw, 1e-5, 1 - 1e-5))
for a in X.values():
    a[~np.isfinite(a)] = np.nan


def stats(y, p):
    tn, fp, fn, tp = map(int, confusion_matrix(y, p >= 0.5, labels=[0, 1]).ravel())
    return dict(
        n=len(y),
        correct=tn + tp,
        accuracy=round(100 * (tp + tn) / len(y), 2),
        balanced=round(50 * (tn / (tn + fp) + tp / (tp + fn)), 2),
        auc=round(float(roc_auc_score(y, p)), 4),
        fp=fp,
        fn=fn,
        tn=tn,
        tp=tp,
    )


def fit_fold(tr, te, o):
    if len(te):
        require(not set(groups[tr]) & set(groups[te]), "leaked case")
        for k, x in X.items():
            steps = [
                SimpleImputer(strategy="median", keep_empty_features=True),
                StandardScaler(),
            ]
            if k in ["face", "audio"] and x.shape[1] > 40:
                steps.append(SelectKBest(f_classif, k=40))
            steps.append(
                LogisticRegression(C=0.1, class_weight="balanced", max_iter=1500)
            )
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Features .* are constant")
                warnings.filterwarnings(
                    "ignore",
                    category=RuntimeWarning,
                    module="sklearn.feature_selection",
                )
                warnings.simplefilter("error", ConvergenceWarning)
                pipeline = make_pipeline(*steps).fit(x[tr], y[tr])
                o[k][te] = pipeline.predict_proba(x[te])[:, 1]
                if k == "dual":
                    scale, reg = pipeline.steps[1][1], pipeline.steps[-1][1]
                    head = DualViewHead(
                        tuple(scale.mean_),
                        tuple(scale.scale_),
                        tuple(reg.coef_[0]),
                        float(reg.intercept_[0]),
                    )
        vec = TfidfVectorizer(
            ngram_range=(1, 2), min_df=3, max_features=400, sublinear_tf=True
        )
        train = vec.fit_transform([texts[i] for i in tr])
        o["text"][te] = (
            LogisticRegression(C=0.5, class_weight="balanced", max_iter=1500)
            .fit(train, y[tr])
            .predict_proba(vec.transform([texts[i] for i in te]))[:, 1]
        )
        # Negative control. Role metadata alone, no transcript, no audio, no images.
        for i in te:
            same = tr[role[tr] == role[i]]
            o["role"][i] = (
                (y[same].sum() + 1) / (len(same) + 2) if len(same) else y[tr].mean()
            )
    o["qwen"][te] = raw[te, 0]
    o["lightman"][te] = (
        0.25 * o["face"][te]
        + 0.25 * o["audio"][te]
        + 0.15 * o["style"][te]
        + 0.35 * o["text"][te]
    )
    for i in te:
        row = vlm[df.blind_id.iloc[i]]
        result = fuse_with_abstention(
            o["lightman"][i],
            row["vlm_alone"],
            guided=row["vlm_fusion"],
            head=head,
            abstain_margin=0,
        )
        require(
            abs(result["vlm_index"] - o["dual"][i]) < 1e-9, "reference scorer mismatch"
        )
        o["fusion"][i] = result["fused_index"]


def empty_scores():
    return {
        k: np.full(len(y), np.nan)
        for k in [*X, "text", "role", "qwen", "lightman", "fusion"]
    }


def folds(idx, seed, n):
    split = StratifiedGroupKFold(n_splits=n, shuffle=True, random_state=seed)
    for tr, te in split.split(idx, y[idx], groups[idx]):
        yield idx[tr], idx[te]


def run(seed):
    o = empty_scores()
    review = np.zeros(len(y), bool)
    thresholds = []
    learned = np.full(len(y), np.nan)
    channels = ("face", "audio", "style", "text", "dual")

    def design(scores, indices):
        return np.column_stack([scores[k][indices] for k in channels])

    for tr, te in folds(np.arange(len(y)), seed, 5):
        fit_fold(tr, te, o)
        # Target <=15% empirical false alerts in inner training predictions.
        # Never use the outer held-out labels to pick a cutoff.
        inner = empty_scores()
        for a, b in folds(tr, seed + 1741, 4):
            fit_fold(a, b, inner)
        require(
            np.isfinite(inner["fusion"][tr]).all()
            and np.isnan(inner["fusion"][te]).all(),
            "invalid inner split",
        )
        # Candidate fixed before the first stack run. Only training cases set
        # scaling, coefficients and intercept. No role or source metadata.
        stack = make_pipeline(
            StandardScaler(),
            LogisticRegression(C=0.1, class_weight="balanced", max_iter=1500),
        )
        stack.fit(design(inner, tr), y[tr])
        learned[te] = stack.predict_proba(design(o, te))[:, 1]
        neg = np.sort(inner["fusion"][tr[y[tr] == 0]])
        threshold = max(
            0.5, float(np.nextafter(neg[-1 - int(0.15 * len(neg))], np.inf))
        )
        thresholds.append(round(threshold, 5))
        review[te] = o["fusion"][te] >= threshold
    require(all(np.isfinite(v).all() for v in o.values()), "missing predictions")
    require(np.isfinite(learned).all(), "stack incomplete")
    o["stack"] = learned
    result = stats(y, review.astype(float))
    result.pop("auc")
    result["thresholds"] = thresholds
    return o, result


o, target = run(42)
if args.astra_dir:
    from astra import compare

    compare(args.astra_dir, E, df, texts, y, groups, role, o["lightman"])
report = {
    "clips": len(df),
    "groups": int(df.case.nunique()),
    "largest_group": int(df.case.value_counts().max()),
    "one_label_groups": int((df.groupby("case").label.nunique() == 1).sum()),
    "distinct_sha256": len(set(hashes)),
    "seed42": {k: stats(y, p) for k, p in o.items()},
}


# Count matched contexts without making an identity assumption.
def matched(keys):
    cells = {}
    for i, k in enumerate(keys):
        cells.setdefault(k, []).append(i)
    eligible = [idx for idx in cells.values() if len(set(y[idx])) == 2]
    return dict(
        groups=len(eligible),
        clips=sum(map(len, eligible)),
        pairs=int(sum(y[q].sum() * (1 - y[q]).sum() for q in eligible)),
        mean_within_group_auc={
            k: round(float(np.mean([roc_auc_score(y[q], s[q]) for q in eligible])), 4)
            for k, s in o.items()
        }
        if eligible
        else {},
    )


report["within_case"] = matched(groups)
report["within_case_and_role"] = matched(zip(groups, roles))
report["defendant_only_role_label_counts"] = [
    int(sum((role == "defendant") & (y == q))) for q in [0, 1]
]
report["media_source_overlap_count"] = sum(
    len({groups[j] for j, s in enumerate(sources) if s == src}) > 1
    for src in set(sources)
    if src.startswith("http")
)
for cut, idx in [
    ("without_largest", groups != np.bincount(groups).argmax()),
    ("defendants", role == "defendant"),
]:
    report[cut] = {k: stats(y[idx], p[idx]) for k, p in o.items()}
report["training_target_15pct"] = target
report["margin_curve"] = []
for i in range(0, 31):
    mask = np.abs(o["fusion"] - 0.5) >= i / 100
    if len(np.unique(y[mask])) < 2:
        break
    report["margin_curve"].append(dict(margin=i, **stats(y[mask], o["fusion"][mask])))
report["selective"] = {}
for margin in (0.08, 0.12):
    idx = np.abs(o["fusion"] - 0.5) >= margin
    report["selective"][str(margin)] = stats(y[idx], o["fusion"][idx])
print(report["seed42"], flush=True)
r = {}
for sd in range(10):
    sub, target = run(sd)
    r[sd] = {k: stats(y, p) for k, p in sub.items()}
    r[sd]["training_target_15pct"] = target
report["median"] = {
    k: {
        v: round(float(np.median([r[i][k][v] for i in r])), 3)
        for v in ("balanced", "auc", "fp", "fn")
    }
    for k in o
}
report["better_splits"] = sum(
    t["fusion"]["balanced"] > t["lightman"]["balanced"] for t in r.values()
)
report["stack_wins"] = sum(
    s["stack"]["balanced"] > s["fusion"]["balanced"] for s in r.values()
)
report["splits"] = r
report["target_median"] = {
    v: float(np.median([s["training_target_15pct"][v] for s in r.values()]))
    for v in ("fp", "fn", "balanced")
}
# Fixed out-of-fold predictions, cluster resampling by catalogue group.
ids = np.unique(groups)
counts = np.stack(
    [
        np.stack(
            [
                np.bincount(2 * y[groups == g] + (p[groups == g] >= 0.5), minlength=4)
                for g in ids
            ]
        )
        for p in o.values()
    ]
)
draws = np.random.default_rng(42).integers(len(ids), size=(5000, len(ids)))
tn, fp, fn, tp = np.moveaxis(counts[:, draws].sum(axis=2), -1, 0)
valid = ((tn + fp) > 0) & ((tp + fn) > 0)
bal = 50 * (tn / (tn + fp) + tp / (tp + fn))


def interval(scores):
    return np.nanpercentile(scores, [2.5, 97.5]).round(2).tolist()


report["ci95"] = {k: interval(bal[i]) for i, k in enumerate(o)}
for k in ("role", "qwen", "lightman", "text", "stack"):
    report["ci95"]["fusion_minus_" + k] = interval(
        bal[list(o).index("fusion")] - bal[list(o).index(k)]
    )
print(report["median"], report["ci95"], flush=True)
args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
