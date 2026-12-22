# Evaluation · 17 December 2026

[Numeric quote check on 180 recordings](recordings.md) · [Comparison on 160 interview claims, dialogue model and retrieval results](dialogue.md)

[Plan recorded before measurement](protocol.md) · [Paired summary](../reports/v15-paired.json) · [Raw reference counts](../reports/validacao-ptbr.json)

## Transcription

Word error rate is the number of substitutions, insertions and omissions divided by reference words. Insertions can take the result above 100%. Subtracting WER from 100 does not give sentence accuracy. Punctuation is removed and accents are retained. Timings are bounded by the reference excerpts. The offline queue does not drop segments. The camera was off during accuracy evaluation.

| Material | Reference words | Edits | WER |
| --- | ---: | ---: | ---: |
| [Previous Tiny pipeline](../reports/v14-tiny-ptbr.json) | 2,691 | 2,156 | 80.12% |
| [Small, new pipeline](../reports/v15-small.json) | 2,691 | 818 | 30.40% |
| [Six later excerpts](../reports/v15-later.json) | 521 | 153 | 29.37% |
| [External FLEURS read speech](../reports/v15-fleurs.json) | 314 | 27 | 8.60% |

The primary comparison reuses 30 [MuPe-Diversidades v1](https://github.com/nilc-nlp/MuPe-Diversidades/tree/59469746c13b3c2b0d8cdd2f23819cb7ba2f1024) stories from 17 states. Their opening excerpts total about 905 seconds. SHA-256 digests and reference counts are checked before decoding. The saved Tiny baseline used a six-second cap. Small uses CPU int8, beam 2, pauses and at most nine seconds of context, a token budget and filters for implausible or repetitive segments. Multiple settings changed. This comparison cannot isolate the effect of model size. One segment was filtered on the primary pass. Omissions still count. Four severe insertion cases contributed 801 baseline errors.

All 30 files improved. The reduction was 49.72 percentage points. A descriptive 95% paired bootstrap interval spans 31.18 to 73.55 points, with 10,000 draws over recordings and seed 42. Shared speakers or recording conditions may reduce independence. These are development data. The second check uses new excerpts after 150 s in six of those files. The external check takes the first 12 distinct sentence IDs in archive order from the [FLEURS PT-BR test split](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/pt_br) and scores the raw reference column. Twelve sentences are not twelve verified speakers. None of these tests certifies accuracy for an unseen person in a live interview.

## Comparison prompts

[Forty scripted pairs](../validation/pairs.py) exercise timing, money, quantities, negation, uncertainty, changes of speaker, context and self-correction. [Results](../reports/v15-pairs.json) preserve the IDs of the seven original false matches. Revised rules keep wording that distinguishes places and trips and abstain when a 12-hour ambiguity could explain different clock values. Scripted differences remained 12/12. These controls informed development and cannot estimate error rates in the field. In particular, zero failures here does not imply zero false positives.

Automatic text can be wrong even if it looks fluent. Low-confidence segments require manual checking before comparison. The system does not authenticate speakers. Errors in speaker labels, omitted questions, proper names and time references can create or hide a difference.

## Live path

The [public 30 s clip at media rate](../reports/v15-live.json) yielded 743 images and 300 audio blocks with no reported queue loss. Six turns were ready at stop and eight after review. The review took 11.8 s in this run. It contains 750 resampled positions at 25 fps. TalkNet returned estimates for 646 positions. This measures coverage. It does not measure whether the right speaker was identified. A second isolated run processed 746 images and 300 audio blocks with no reported queue loss, 722 scored positions and a review ready in 11.6 s. An analysis shown in the standalone example predates this run and contains three documented manual corrections.

Visual references use medians and median absolute deviations. Markers for tilt and lip aperture require three consecutive frames above their respective thresholds. A break in tracking longer than 600 ms resets the visual reference. A brief movement marker describes a coefficient excursion over 60–500 ms with at least two elevated samples. Camera angle, ordinary blinks and frame loss all affect it. There is no validated link here between these markers and a person's honesty or internal experience.

A prospective study would need consented new participants, independent annotations, speaker-separated evaluation, and denominators for false prompts and missed differences. No such study was run.

## English archive checks

[Archive Lab](archive.md) documents two recognition passes, the camera-cut control, 20 English comparison cases and the latest media-rate replay. No English population word error rate is available.

## Version 0.17 · Speech review and independent case splits

A 30-second replay of the public Portuguese interview processed 744 frames and 300 audio blocks. It reported no missed blocks or delayed items. Review produced eight turns and TalkNet scored 570 of 750 output positions. One turn lacked reliable word alignment, so the player offered a whole-turn replay.

A word with a decoder score below 0.40 is marked for review. Numbers and negations use an experimental 0.80 cutoff. Missing scores, misalignment, incomplete turns and weak segments also trigger review. These rules identify passages to check. We have no measured reduction in word error rate attributable to the flags. Humans must verify any important quote against the source.

The [courtroom study](benchmark-vlm.md) uses a separate offline research pipeline. Individual scores never enter the live review.
