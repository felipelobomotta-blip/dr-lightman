# What did the extra evidence change?

We checked **160 interview statements** from 160 different speaker names and dates in [LIAR2](https://huggingface.co/datasets/chengxuphd/liar2). Each panel contains 40 claims rated True and 40 rated False. These are published text summaries of factual claims. There was no video, audio or full interview transcript in either panel. The target was an editorial rating. A false statement gives no direct evidence of a speaker's intent.

| Comparison | Astra alone | With Lie To Me | Corrected | Introduced | Difference in percentage points (95% interval) | Paired p |
|---|---:|---:|---:|---:|---:|---:|
| First 80 | 76 | 76 | 1 | 1 | 0 (−3.75 to +3.75) | 1.000 |
| Next 80, raw | 71 | 73 | 4 | 2 | +2.50 (−3.75 to +8.75) | .688 |
| Next 80, fallback | 71 | 74 | 4 | 1 | +3.75 (−1.25 to +10.00) | .375 |

**No statistically established advantage.** One first-panel change was an error on a claim where search returned nothing. We then fixed a rule for a fresh panel. Keep the unaided decision whenever no excerpt is available. The two follow-up rows share all 80 examples. Applying that rule to the first panel after seeing its score would overstate the evidence.

On the second panel, the fallback reduced false alerts from six to five and missed false claims from three to one. The mean squared probability error (Brier score) fell from 0.0838 to 0.0705. Search returned 192 excerpts for 69 first-panel claims and 167 for 63 follow-up claims. The independent local decision rule required consistent signals from two hosts. **It abstained on all 160**. An abstention is neither a correct answer nor evidence for the statement.

## What the readers saw

Each arm used fresh GPT-6.3 Astra readers at medium effort, two readers per arm and panel. They received the same speaker, statement, context and date, without publisher IDs, target labels, explanations or other predictions. The assisted arm also received up to three automatic search results with links and local signals. Reader variability and prior exposure to public claims can affect both arms. The follow-up samples the same collection's train file. This project did not fit models on it. Speaker names and dates are disjoint across panels. Aliases and foundation model training data remain unknown.

The research script chooses four English search terms. Live users can edit their own terms. Searches are retrospective, may contain later reporting and can retrieve unrelated events. Remaining errors and high baseline scores leave little information about small differences. These are paired exploratory comparisons with a two-sided exact McNemar test and 20,000 paired bootstrap resamples. The CLI review in the app is a separate feature. These scores do not measure arbitrary CLI accounts or audio analysis.

[First protocol](dialogue-protocol.md) · [Follow-up protocol](dialogue-replication.md) · [First readings](../validation/panel-readings.json) · [Follow-up readings](../validation/replication-readings.json) · [First scores](../reports/panel-v23.json) · [Follow-up scores](../reports/replication-v23.json)

## Did the local dialogue model help?

A [small classifier](../src/lightman/dialogue.py) combines multilingual inference in both directions with differences in numbers, negation and wording. It learned from 27,894 selected pairs in 27,184 English DECODE training dialogues. Thresholds were set on development data. In the live app, answer comparisons stay within a speaker and exclude overlapping or uncertain turns. Single interview claims have no previous answer, so this model could not contribute to the 160-claim study.

| DECODE main test | Contradictions caught out of 2,108 | False alerts out of 2,108 |
|---|---:|---:|
| Previous strict | 52 | 2 |
| New strict | 361 | 18 |
| Previous broad | 403 | 59 |
| New broad | 743 | 94 |

Strict precision was 95.3% in this balanced test. Strict recall was only 17.1%. Broader review reached 35.2% recall at a higher false alarm rate. On the human–bot split, strict caught just 30 of 382 with four false alerts. Both test splits were examined in the previous release. We found 22 test identifiers also seen in training or development, with no exact full-dialogue text duplicates across those boundaries. These are regression checks. Performance in Portuguese and real interviews remains unmeasured.

[Model scores](../reports/dialogue-v23.json) · [Earlier strict](../reports/decode-v22.json) · [Earlier broad](../reports/decode-review-v22.json)

## Is the search ranking better?

On 300 [SciFact](https://huggingface.co/datasets/BeIR/scifact) queries, nine candidates per query were selected from 5,183 documents by weighted term overlap without access to relevance judgments. Only 171 candidate lists contained a relevant document. We compared the same lists using the earlier keyword method and the new local ranking with full claim text, title matches, number matches and duplicate suppression.

The share with a relevant document among three excerpts rose from **132/300 to 149/300** (25 gains, eight losses). Mean reciprocal rank at three rose from 0.375 to 0.448. This is an offline document retrieval check on scientific abstracts. It does not test the availability or factual reliability of live web sources. [Retrieval scores](../reports/retrieval-v23.json)

## Reproduce the checks

* Run `python validation/score_dialogue_panel.py` offline to replay the paired comparisons. To verify the labels, frozen input hashes and overlap, save train.csv, valid.csv and test.csv from [this revision](https://huggingface.co/datasets/chengxuphd/liar2/tree/12ad1a68e4256d0fab1701396e18873393cdc248) in one folder. Run `python validation/audit_interviews.py FOLDER`. See the [selection code](../validation/interview_panel.py) and [reader preparation](../validation/prepare_readers.py). The release excludes third-party excerpts and full snapshots. New searches and model readings may differ.
* For training use the [official archive](https://parl.ai/downloads/decode/decode_v0.1.zip), install the [optional inference model](interviews.md), NumPy and SciPy, and run `python validation/train_dialogue.py decode.zip EXISTING_OUTPUT_FOLDER`. Do not overwrite the shipped coefficients when experimenting.
* With PyArrow installed, save [the corpus and queries](https://huggingface.co/datasets/BeIR/scifact/tree/b3b5335604bf5ee3c4447671af975ea25143d4f5) as corpus.parquet and queries.parquet. Save [the test judgments](https://huggingface.co/datasets/BeIR/scifact-qrels/blob/2938d17dc3b09882fdb8c12bbbe2e2dc0e75a029/test.tsv) as qrels.tsv. Run `python validation/retrieval_check.py FOLDER`.
