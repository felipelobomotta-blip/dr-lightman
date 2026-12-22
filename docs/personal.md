# Does the speaker's own baseline improve accuracy?

**No improvement in decisions.** Personalized fusion and GPT-6.3 Astra selected exactly the same clip for all 48 unseen speakers. Both were correct on 42 pairs. Removing the local voice channel also left every fused choice unchanged.

[Download the offline comparison](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.22.0/Lie-To-Me-Benchmark.html) · [Locked protocol](personal-protocol.md) · [Aggregate scores](../reports/personal-v20.json)

## What the app measures

In the live transcript, assign the same answer number to clear passages from the same speaker. **Speaker baselines** compares the latest answer with the median of at least two earlier non-overlapping usable answers from that number. It shows pitch in Hz, the difference in semitones and estimated words per minute. Reassigning a passage updates both speakers. **Start fresh** begins a new baseline without deleting the transcript.

Only the visible window of up to 24 turns counts. Question turns, uncertain text and short or poorly voiced passages cannot establish a reference. The microphone can capture multiple voices. Listen for overlap before assigning a passage. These measurements are descriptive. The app does not identify speakers, call Astra or display a truth score.

We exercised the live path with the project's recorded Portuguese demo. Five of six transcript turns supplied voice measurements. All 300 audio blocks were processed, with zero missed blocks or delayed text events. Edge tests used the recorded turns to check separate assignments, reassignment and reset at desktop and mobile widths. This is a replay test. Physical webcam and microphone capture were not exercised in this study.

## What the experiment measures

We used [POLLY by Bai, Bolonkin, Regunath and Subrahmanian (2022)](https://www.mbolonkin.info/research/polly/) for research. See the [paper](https://doi.org/10.1145/3536221.3556617) and [catalog format](https://www.mbolonkin.info/research/polly/dataset/README.txt). The task is forced choice between two clips catalogued under the same speaker. The researcher-provided F clip has a link to a fact check. The T clip is a comparison. We did not independently verify every statement. Participants are public figures and may be recognizable to a pretrained system.

The catalog contains 148 rows with 76 distinct speaker keys. Four lack an opposite-label counterpart. We also excluded two mixed-language pairs, one marked as dubbed on both sides and one with the verification link on the opposite label. The resulting 68 speakers were randomly split into 20 development and 48 evaluation speakers, with no overlap of speaker keys or source URLs between sets. We used a new corpus outside the earlier card and trial experiments. The source metadata was accessible to the analyst. No fresh recruitment or independent preregistration took place.

**The webcam and benchmark use different references.** The dataset has no sequence of prior interview answers. The research code uses the opening two seconds of each clip as a reference and compares the three later two-second windows with it. The two sets of changes are then contrasted within speaker. This tests short-window personalization under a paired prompt. It does not validate a live answer in isolation, infer intent, or establish an 87.5% real-world lie detection rate.

| Method | Correct pairs | Accuracy | Brier score ↓ |
| --- | ---: | ---: | ---: |
| GPT-6.3 Astra | 42/48 | 87.50% | .07529 |
| Personalized fusion | 42/48 | 87.50% | .07354 |
| Fusion without local voice | 42/48 | 87.50% | .07444 |
| Local voice and language | 26/48 | 54.17% | .24580 |
| Local language only | 26/48 | 54.17% | .24277 |

For the two main systems the speaker bootstrap 95% interval for accuracy was 77.08–95.83%. No decisions disagreed (exact two-sided McNemar p = 1). The empirical paired accuracy interval collapses to zero when every observed decision agrees. It is uninformative about disagreement on future speakers. The local voice features alone changed six local decisions, correcting three and losing three. The fusion did not correct any of the six Astra errors.

The Brier score is the mean squared error of the probability assigned to B being the false-labelled clip. For fusion minus Astra, the difference was −.001754 with a supplementary paired 95% interval of −.007867 to +.003312. For fusion versus the version without local audio, the difference was −.000904 (−.002176 to +.000168). Neither establishes a reliable advantage. The reported intervals use 20,000 paired speaker draws with seed 20261220. They exclude uncertainty from model reruns, translation and annotation errors.

### Audit of available signals

Each packet included the supplied transcript or automatic translation and four evenly spaced audio windows with three frames per window. Development used two fresh GPT-6.3 Astra readers and evaluation used four new readers in batches of 12 pairs. Agents ran through Codex at medium reasoning effort with the [locked task](personal-protocol.md). Neither names from the catalog nor labels were passed as metadata. Visible graphics, names in speech, editing and recognition remain potential shortcuts. These were procedural instructions rather than an externally audited isolation mechanism.

A channel required a usable reference and at least two later windows on both clips. In development 19 pairs passed for voice and three for single-face geometry. We disabled geometry before holdout scoring. The local voice model uses pitch, pitch range, voiced coverage and quiet time. Missing voice features give a zero contrast. An L2-regularized logistic model without an intercept combines those changes with differences in six language features. Astra received the images as well as audio and text. A local update is capped at 35% and shrinks as the Astra probability approaches 0 or 1. The cap was chosen from 20%, 35% and 50% by development Brier loss. The development local model scored 6/20 under leave-one-speaker-out validation, versus 17/20 for Astra.

| Sensitivity check | Both systems |
| --- | ---: |
| Usable voice in both clips | 31/36 |
| Both clips share a source URL | 37/42 |
| Excluding four flagged speaker or dubbing issues | 38/44 |
| Excluding all eight flagged pairs, exploratory | 35/40 |

We stopped to review possible answer leakage before scoring. In one pair the broadcast visibly challenged the speaker's claim. Other warnings included fact-check program graphics, a partial signal loss and transcript mismatches. The primary result retains every pair. The additional 40-pair check drops all reader flags. These warnings limit interpretation even where aggregate accuracy stays the same.

## Reproduction

Use an authorized copy of the research archive outside the project and the research dependencies from the [earlier replay](benchmark-vlm.md#rebuilding-the-results), plus FFmpeg, MediaPipe, OpenCV and the local face model. Place POLLY.zip and the unmodified dataset.csv saved as catalog.csv in STUDY.

```powershell
python validation/polly_packets.py STUDY
python validation/polly_features.py STUDY
```

Give only the development packets to the first two readers, ten pairs each. Save their ordered 20 integer probabilities for B in reader-dev.json, under STUDY. Freeze with `python validation/polly.py STUDY` before any holdout calls. Record the printed SHA-256. The lock binds code, media features, training scores, and local holdout predictions. The comparison script checks every packet against its recorded digest.

Obtain ordered scores for pairs 021–068 with four fresh readers. Save reader-test.json, review-flags.json (speaker or dubbing issues) and all-flags.json (broader quality check) as JSON arrays in STUDY. Flag lists use numeric pair IDs. Run `python validation/polly_review.py STUDY YOUR_DIGEST`. The task depends on research-only files and individual reader outputs. We publish only aggregates. Fresh model calls may differ. The downloadable dashboard can be rebuilt with `python scripts/benchmark.py` using the included reports.
