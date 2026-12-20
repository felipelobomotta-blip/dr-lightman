# What do pictures and sound add?

[Download the offline explorer](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.19.0/Lie-To-Me-Benchmark.html) · [Aggregate results](../reports/astra-v18.json) · [Scorer](../validation/paired.py)

**GPT-6.3 Astra matched 103 of 120 courtroom labels. It matched 91 with the transcript alone.** That difference tells us something about these recordings. A courtroom, a news edit or a witness’s choice of words can give away the source. The experiment cannot isolate microexpressions or measure whether a particular statement was deliberately false.

## Experiment 1 · Public trial footage

The [Michigan trial corpus](https://web.eecs.umich.edu/~mihalcea/papers/perezrosas.icmi15.pdf) uses outcomes including conviction, acquittal and exoneration as evidence. We kept the [same 120 distinct clips, 32 case groups and five folds](benchmark-vlm.md) as the prior study. The reference set has 61 positives and 59 negatives. A false alert means predicting positive on a reference negative. A miss means predicting negative on a reference positive.

| Method | Matches | Accuracy (95% interval) | False alerts | Misses | Balanced accuracy | ROC AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dr. Lightman | 77 | 64.17% (53.57–73.08) | 16 | 27 | 64.31% | .7033 |
| GPT-6.3 Astra | 103 | 85.83% (78.02–93.94) | 9 | 8 | 85.82% | .9453 |
| Fixed combination | 99 | 82.50% (72.53–89.77) | 10 | 11 | 82.51% | .9228 |
| Astra with transcripts only | 91 | 75.83% (63.87–86.76) | 11 | 18 | 75.92% | .8822 |
| Catalogue role alone | 90 | 75.00% | 29 | 1 | 74.60% | .6816 |

**What changed on the same clips?** Combining the models fixed 10 Astra errors and introduced 14. The paired 95% interval for the accuracy change was −13.48 to +3.66 percentage points. The data do not establish a winner between those two methods. We kept the original weights.

**Follow-up controls.** Adding sampled images and sound to the separate text run corrected 14 decisions and lost two (paired interval +3.16 to +19.28 points). Only seven cases had both labels. On those 68 clips Astra matched 56. Within the five case-and-role groups containing both classes (50 clips), mean AUC was .8986 for multimodal Astra and .8954 for transcript-only Astra. These are exploratory comparisons. The small difference in ranking within those groups gives little evidence that facial movements explained the overall score.

### Inputs and blinding

* **Dr. Lightman** names the original local research model inside Lie To Me. Case-held-out scores use 25% face, 25% audio, 15% language style and 35% transcript TF-IDF. We reproduced the earlier aggregate report without changes. The earlier Qwen output is never used in these three scores.
* **Astra** ran as four fresh GPT-6.3 Astra Codex agents at medium reasoning effort, each assigned 30 randomly ordered examples without the parent conversation. Each received the supplied transcript, a six-frame contact sheet and up to eight seconds of centered mono audio at 16 kHz. Packets contained no label, original filename, case field, role field or local prediction. Agents were instructed to read only their packet. This is procedural blinding. Recognizable footage, on-screen text, batch context, prior exposure and other clues remain possible. No independent isolation audit was performed.
* **Combined** uses 0.72 × Lightman + 0.28 × Astra. Every method uses a 0.50 positive threshold including ties. All 120 examples count. Scores are uncalibrated. These arms had different representations and training opportunities. The local model analyzed longer signals and had supervised training on other cases. The Astra run used sampled inputs without task-specific fitting.
* **Controls** used four new agents with the same batches and transcripts alone. This follow-up was chosen after the primary run. Agents flagged punctuation artifacts, narration, silence and mismatches between the transcribed speaker and the centered audio. We kept these examples. There was one run per condition.

## Experiment 2 · Can the models recognize an invented object description?

[Soldner, Pérez-Rosas and Mihalcea (2019)](https://aclanthology.org/N19-1175/) annotated 25 recorded games in which a guest describes a hidden object. The object gives researchers a concrete reference. They treated behavior as deceptive by default unless speech accurately described the object. A joke, filler or partial description can therefore have a misleading label. We relied on the researchers’ annotations without independently inspecting the objects.

The [released archive](https://web.eecs.umich.edu/~mihalcea/downloads.html) includes timed annotations, without raw video. **All three arms used only guest text and duration.** We manually selected one concrete first-round description per guest. The [fixed indices](../validation/box_claims.py) exclude host guesses and reveals. Selection was exploratory. The analyst saw an example with annotations while checking the format. A fresh Astra agent saw only shuffled descriptions and durations. Each target is the majority label by overlapping guest speech time. For a sensitivity check, we also counted the 13 descriptions covered throughout by one label.

| Method | Matches out of 25 | Accuracy (95% interval) | False alerts out of 13 | Misses out of 12 | Single label only |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dr. Lightman, language only | 12 | 48% (28–68) | 7 | 6 | 5/13 |
| GPT-6.3 Astra | 12 | 48% (28–68) | 7 | 6 | 5/13 |
| Fixed combination | 14 | 56% (36–76) | 7 | 4 | 7/13 |

The combination beat the larger class by one example. Its paired interval against Astra spans −12 to +28 points. On the smaller subset, guessing the larger class would match 9 of 13. The local model used its original two language components, rescaled to 30% style and 70% TF-IDF and trained on the 120 trial examples alone. No model was fitted to the game. Changes in domain, inputs and class definitions prevent a direct comparison between the two experiments.

## Audit and replay

The [scorer](../validation/paired.py) uses 10,000 paired bootstrap draws with replacement, resampling complete cases for trials and guests for the game (seed 42). Percentile intervals are conditional on fixed predictions. They omit variation from model sampling, training, selection and reference errors. The study was exploratory and was not preregistered. No report contains clip identities or individual assessments.

With the [private trial inputs and Python environment](benchmark-vlm.md#rebuilding-the-results), FFmpeg and the original Michigan game ZIP saved as `STUDY/box.zip`, run these commands. Use a private directory outside the repository for STUDY.

```powershell
python validation/trial_packets.py DATA STUDY/input
python validation/box_claims.py STUDY/box.zip
```

The first command creates B1 through B4 and T1.json through T4.json. The second prints the 25 blinded descriptions and durations. Keep the two trial conditions in separate fresh contexts. The scoring instruction was to estimate the probability (integer 0–100) that the research dataset labels each utterance deceptive, using only supplied evidence, without identifying anyone, judging guilt, relying on protected traits, recalling cases, looking anything up or imposing a quota. For the game, the target was a deceptive versus accurate description of the actual hidden object.

Freeze each condition as an ordered JSON array of integer scores. Save the four concatenated multimodal batches as `trials.json`, the four concatenated text batches as `text.json` and the game batch as `box.json` under STUDY. Ordering is essential. Neither private inputs nor per-clip scores ship with the software. Fresh model calls can differ.

```powershell
python validation/courtroom.py DATA --out STUDY/replay.json --astra-dir STUDY
```

This writes STUDY/comparison.json. Anyone can rebuild the interactive display from the public aggregates with `python scripts/benchmark.py`. Live capture stays local and does not call Astra.

## What remains untested

A convincing test would record previously unseen, consenting speakers under both conditions, with independently logged facts, balanced topics and roles, identical media windows, no revealing overlays and a locked scoring rule. [Bag of Lies](https://iab-rubric.org/index.php/bag-of-lies) requires institutional authorization. The [Miami database](https://www.lloydsocialdetectionlab.com/research-materials) requires a signed usage agreement. Neither was included. These measurements cannot validate a webcam lie detector, diagnose emotions or support decisions about individuals.
