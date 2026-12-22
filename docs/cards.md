# Does adaptive fusion beat Astra on new players?

**No.** In the primary test, GPT-6.3 Astra matched 43 of 63 starting-card records. Adaptive fusion matched 38, two more than fixed fusion. It corrected three Astra errors and introduced eight. A constant prediction of “matches the card” would score 39.

[Offline explorer](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.24.0/Lie-To-Me-Benchmark.html) · [Locked primary protocol](card-protocol.md) · [Primary results](../reports/cards-v19.json) · [Follow-up protocol](card-followup.md) · [Follow-up results](../reports/guarded-v19.json)

## What was verified

We used the public YouTube subset of [Werewolf Among Us by Lai et al.](https://aclanthology.org/2023.findings-acl.411/), pinned to [this revision](https://huggingface.co/datasets/bolinlai/Werewolf-Among-Us/tree/4bca742d186b788aba9f252e967e97665b23f8d7/Youtube). The project supplies player order, speaker timestamps, dialogue, video, starting cards and final cards. It is independent of the [courtroom and object-game studies](astra.md).

One Night Ultimate Werewolf players can exchange cards. We scored only the player's first eligible statement of their own **starting** role in a game. The positive class is a mismatch between that role and the annotated starting card. The original research annotated gameplay. Our study derived these binary targets. We checked all 107 scored seats and starting cards against the separate game records from the same release. Two games used duplicate display names in the split metadata. The eligibility rule already excluded ambiguous speakers.

A recorded mismatch can be a bluff, joke, memory error, transcription error or speaker mix-up. We cannot independently establish a player's intent. These findings should never be used to judge a person, diagnose emotions or infer webcam accuracy.

## Primary test · 63 declarations, 19 unseen players

The test covered 17 games from 16 source videos. No listed player name or source video overlapped development. Name matching cannot rule out aliases. There were 39 matching declarations and 24 mismatches. False alerts are wrong flags on matching declarations.

| Method | Correct | Accuracy | Balanced accuracy | False alerts | Misses | ROC AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra | 43 | 68.25% | 64.74% | 8 | 12 | .7591 |
| Recalibrated Astra | 43 | 68.25% | 64.74% | 8 | 12 | .7591 |
| Local model | 27 | 42.86% | 42.63% | 22 | 14 | .4156 |
| Fixed 72% local + 28% Astra | 36 | 57.14% | 53.37% | 12 | 15 | .5214 |
| Adaptive fusion | 38 | 60.32% | 57.53% | 12 | 13 | .5641 |

The adaptive change relative to Astra was **−7.94 percentage points**. The 95% paired bootstrap interval was −15.79 to −1.61 points grouping by recording and −18.92 to +2.44 grouping by speaker. The source and speaker groupings overlap. Neither interval accounts for both dependencies or for model reruns. The difference from fixed fusion was +3.17 points (−2.99 to +9.09).

Blinded readers flagged nine windows with missing, unclear or partially masked role words. Excluding these, Astra matched 37/54 and the adaptive model matched 33/54. Some faces were partially cropped and one voice appeared to come from a different seat. We retained the published annotations. The local model disagreed with Astra on 28 decisions. Astra got 22 of these right. Giving Astra a median weight of only 34.6% was costly.

## Exploratory follow-up · 44 declarations, 7 players

After seeing the primary loss, we froze a second rule limiting local corrections before obtaining predictions for the remaining eligible videos. It reduces the local share when Astra is decisive or the two models disagree and the local score is weak. The 17 games came from only three unseen recordings. Five of seven scored players appeared in development. This changes the population. Keep the results separate.

| Method | Correct | Accuracy | Balanced accuracy | False alerts out of 28 | Misses out of 16 |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra | 25 | 56.82% | 51.34% | 8 | 11 |
| Local model | 31 | 70.45% | 67.41% | 6 | 7 |
| Fixed blend | 27 | 61.36% | 57.59% | 8 | 9 |
| Original adaptive rule | 27 | 61.36% | 57.59% | 8 | 9 |
| Bounded blend | 26 | 59.09% | 54.46% | 8 | 10 |

The bounded blend gained two decisions and lost one against Astra. Always guessing the majority class would score 28/44. Six audio windows had missing or partially audible role words. All counted. Three recordings cannot support a claim of reliable improvement. We have kept both rules in the offline research pipeline. Neither is a live verdict.

## What each model saw

* We concatenated the published split files in train, validation and test order and defined a new split by roster. The [extractor](../validation/werewolf.py) accepts direct past-tense declarations marked as identity declarations, skipping ambiguous speakers, questions, quoted statements and selected hypothetical language. This narrow filter does not cover every possible bluff.
* The local dialogue model learned from **205 declarations in 97 games**. The first 32 eligible development games provided 71 examples for audiovisual training and gate calibration. Local predictions for calibration excluded every game from the same source recording. Those 71 examples are a subset of the 205. The local model uses 80% regularized dialogue features and 20% room audio and whole-frame movement. It is specific to this task. The fixed blend preserves the earlier weights with this new local model.
* Fresh GPT-6.3 Astra agents in Codex at medium reasoning effort read three calibration batches, three primary batches and two follow-up batches. They received no outcome fields or other scores. Agents were instructed to use only the supplied evidence, with no quota, episode lookup, identification, demographic profiling or recall. Each estimated the probability of a starting-card mismatch as an integer from 0 to 100. The same Astra prediction feeds each blend. We scored every row at a 0.50 threshold including ties. Blinding was procedural. Training exposure, contextual clues and batch effects remain possible.
* Both arms used the same source packets. Each contained a target transcript, up to five preceding turns, claimed role, seat, elapsed time, four frames spaced 650 ms apart and six seconds of audio beginning one second before the annotated timestamp. We cropped out visible card graphics. The follow-up moved the crop down on one wide-angle source. Audio can include multiple speakers. These are sampled video inputs.
* The [gate](../src/lightman/adaptive.py) learns how much to trust each prediction using distance from 0.50 and signal availability. The [bounded variant](../src/lightman/guarded.py) limits local influence to at most 40%. Code and inputs were locked locally before each respective prediction round. The analyst could inspect the source media and metadata. The study was not externally preregistered.

## Replay

Use the [research environment](benchmark-vlm.md#rebuilding-the-results), OpenCV and FFmpeg. Choose a new private directory outside the checkout. The optional download checks 69 pinned inputs, about 1.3 GB. No media, per-claim scores or transcripts are distributed here.

```powershell
python validation/wolf_inputs.py STUDY --download
python validation/werewolf.py STUDY
```

Score C in numeric packet order, batches of 24, 24 and 23. Save the 71 integers as a JSON array in STUDY/C.json. Run the next command before scoring H. It prints a digest for your run.

```powershell
python validation/wolf_study.py STUDY
```

Score H in three batches of 21. Save STUDY/H.json and the one-based audio review flags in STUDY/audio_flags.json. Pass the printed digest to the next command.

```powershell
python validation/wolf_study.py STUDY --score YOUR_DIGEST
```

The output is STUDY/result.json. [The follow-up](../validation/wolf_followup.py) pins the original primary freeze. It uses --render to create E, then a separate freeze, two batches of 22 and its own --score digest. A new study needs its own primary commitment. Fresh model outputs can differ. Rebuild the public dashboard with `python scripts/benchmark.py` without access to any private files.
