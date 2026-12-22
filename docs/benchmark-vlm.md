# Can a shortcut beat a multimodal model?

Select **Earlier Qwen study** in the [offline explorer](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.22.0/Lie-To-Me-Benchmark.html) · [Aggregate counts](../reports/courtroom-v17.json) · [Evaluation code](../validation/courtroom.py)

**Yes, on this dataset.** On a fixed split, a classifier using only the catalogue role matched 90 of 120 reference labels. A model combining face movement, audio, transcripts and Qwen matched 81. That is a warning about the evaluation design. It provides no reason to judge a person by their role in court.

The [original research by Pérez-Rosas and colleagues](https://web.eecs.umich.edu/~mihalcea/papers/perezrosas.icmi15.pdf) describes how trial outcomes and other evidence were used to label clips. Legal outcomes cannot verify every claim in a statement. The numbers below measure agreement with those proxy labels. They do not establish accuracy for deception, emotions or live webcam use. This earlier study used Qwen. [See the separate GPT-6.3 Astra experiment](astra.md).

## A reference split anyone can inspect

There are 61 reference positives and 59 reference negatives. A false alert means a negative clip scored positive. A miss means a positive clip scored negative. The reference split groups clips by catalogue case into five folds with seed 42. Each prediction comes from a fold where that case was held out. Statistical models and preprocessing are fitted within training folds. Pretraining overlap with the footage is unknown. Case separation does not guarantee speaker separation.

| Evidence | Correct | Balanced accuracy | ROC AUC | False alerts | Misses |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen only, direct prompt | 62 | 52.24% | .5558 | 8 | 50 |
| Face | 75 | 62.53% | .6195 | 21 | 24 |
| Voice | 74 | 61.71% | .6391 | 21 | 25 |
| Transcript TF-IDF | 81 | 67.48% | .6949 | 20 | 19 |
| Lightman research ensemble | 77 | 64.31% | .7033 | 16 | 27 |
| Qwen, supervised two-view model | 72 | 59.88% | .6296 | 28 | 20 |
| Lightman + two-view Qwen, fixed weights | 81 | 67.50% | .7580 | 19 | 20 |
| Learned weights | 81 | 67.45% | .7513 | 21 | 18 |
| Training-derived stricter cutoffs | 85 | 71.01% | — | 11 | 24 |
| Role alone, diagnostic control | 90 | 74.60% | .6816 | 29 | 1 |

The combined model matched four more clips than the Lightman ensemble and produced three more false alerts. A paired case bootstrap, using 5,000 draws from the fixed out-of-fold results, gave a 95% interval of **−3.12 to +9.18 percentage points** for the difference in balanced accuracy. For the combined model the interval was 52.63%–78.42%. These descriptive intervals exclude uncertainty from retraining and model selection.

## Where the result breaks down

- **Role confounding.** All 30 clips catalogued simply as “witness” carried the same negative label. The role control learns smoothed frequencies from training cases only. It cannot show which cues the other models used.
- **Case imbalance.** Only 7 of 32 groups contain both labels. One group contributes 32 clips. Removing it from scoring lowers combined balanced accuracy to 64.44%. Among defendants the combined model flagged 10 of 25 reference negatives. Only five case-and-role groups have both labels. In those groups the mean within-group AUC is .5959 for fixed fusion and .8184 for transcript TF-IDF. This small exploratory check uses 50 clips. Its 116 pairs are dependent.
- **Abstention.** Ignoring scores within 0.08 of 0.50 yields 32 correct among 40 scored clips. The 80 skipped clips still count toward the coverage denominator. This setting cannot support an 80% claim across the dataset.

## Which changes held up?

We repeated five-fold evaluation with seeds 0 through 9 on the same recordings. Median balanced accuracy was 67.22% for the Lightman ensemble and 69.95% for fixed fusion. Fixed fusion won 8 of 10 comparisons. The partitions reuse the same people and footage.

Two alternatives were tested on four inner case-grouped folds in each outer training set. The learned alternative standardized five channel outputs and fitted a class-balanced logistic model with C = 0.1. It won only 3 of 10 comparisons against fixed weights, with a median balanced accuracy of 67.83%.

The stricter alternative picked a cutoff at or above 0.50 targeting at most 15% false alerts on inner training negatives. Held-out false alerts fell on all ten splits. Median false alerts decreased from 16.5 to 8.5 while misses increased from 21 to 35.5. Median balanced accuracy fell to 64.065%. The target was exceeded on the reference split with 11 of 59 false alerts. Both alternatives remain experiments. None of these research models runs on webcam subjects.

## Implementation and provenance

The study uses 120 distinct files verified by SHA-256 from the 2016 Real-Life Trial release. The catalogue duplicates truthful entry 008 and lacks 009. Entry 009 was excluded. We checked clip IDs, labels, case fields and supplied transcripts across the local inputs. No case names, raw trial media, transcripts, identifiable predictions, face crops or trained heads are shipped.

This replay refitted the statistical models using previously extracted features and cached local Qwen3-VL-4B-Instruct outputs. The uniform view used six chronological frames and the first 750 transcript characters. A second view used selected close-ups and measured features with the same transcript excerpt. Qwen saw still images. The audio features were extracted separately. This experiment cannot estimate performance from automatic transcription in the field.

The Lightman blend uses 25% face, 25% audio, 15% language features and 35% transcript TF-IDF. Fixed fusion uses 72% of this blend and 28% of the fitted two-view score. Eight A/B token log odds feed a standardized logistic regression trained only on other cases. A previous local prototype averaged four raw log odds from one view. In a separate replay it gave 45 false alerts and missed 5 positives. The corrected helper requires two complete views and a fitted head and abstains when evidence is missing. Its outputs are checked against the reference pipeline for every held-out prediction. Treat model scores as research indices, never as individual probabilities of dishonesty.

### Rebuilding the results

Use Python 3.11 and the local research environment with NumPy 2.4.6, pandas 3.1.2, SciPy 1.17.1 and scikit-learn 1.9.1. The replay requires separately authorized local media and matching extraction caches. These private inputs are not included in the public ZIP. Anyone can inspect the public aggregate counts and rebuild the explorer without those inputs.

```text
DATA/
  real_life_trial/Real-life_Deception_Detection_2016/
    README.txt
    Clips/
    Transcription/
  extracted_trials/
    lightman_trials_120.csv
    trials_metadata.json
    vlm_qwen3_4b_results_v2.jsonl
```

```powershell
python -B validation/courtroom.py DATA --out reports/courtroom-v17.json
python -B scripts/benchmark.py
python -B -m unittest discover -s tests
```

The next decisive test would use a new consented sample with both conditions per speaker, independently verifiable facts, balanced topics and roles, and a frozen speaker-disjoint evaluation protocol. The [later Astra experiment](astra.md) used sampled media from these cases and a second, text-only game dataset.
