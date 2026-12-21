# Launch clocks · controlled test protocol

Frozen before model readings. This is a test of source lookup and short context on new footage. It is separate from the POLLY speaker task. No claim about a speaker's sincerity is possible.

* Use the 19 STS missions from 115 through 134 with launch footage in the NASA library selection. Exclude 118 (recap). One video and one target per mission. All are new to our project comparisons. Prior exposure during model training is unknown.
* Use the displayed Florida launch minute on each [NASA mission page](https://www.nasa.gov/mission/sts-119/) as the scoring convention. Drop any seconds. The developer examined source formats and example times while writing the parser. The readers receive no NASA time key, predictions, filenames from NASA or original metadata.
* Construct two consecutive same-speaker statements. Crew size introduces the mission. The second statement either names the mission or uses “It”. Change nine times by 4–18 minutes in either direction. Use the seed and sampling in [shuttle.py](../validation/shuttle.py). These statements are written for the test. They are not quotations or ASR output.
* In each arm two fresh GPT-6.3 Astra agents (medium, packets 1–10 and 11–19) independently read disjoint batches. Each sees both statements, four frames at uniform intervals and five seconds of sound starting a quarter of the way through the clip. No searches or tools beyond reading packets. Give the second arm the same additional launch-minute table used by the checker, extracted from the [mission list](https://en.wikipedia.org/wiki/List_of_Space_Shuttle_missions). This compilation may draw on NASA. It is a separate extraction, not independent corroboration. Differences in rounding count as errors against the chosen convention.
* Primary comparison is exact accuracy of Lie To Me with context and sources versus unaided Astra. Astra returns integer probability of an incorrect time, 50 or above counts as incorrect. Override Astra only for a supported or conflicting final statement. Otherwise retain its call. No learned weights or threshold tuning. Also report Astra with the table, sources without context, memory without sources and local coverage. The checker uses only supplied text and records, so video-only accuracy cannot be inferred.
* Report false alarms, misses, wins and losses, exact two-sided McNemar p and a 95% percentile interval on paired accuracy differences from 20,000 mission resamples (seed 21063). One primary comparison, alpha .05. Other contrasts descriptive. No dropping or replacing misses. A win over unaided Astra would test the value of supplying records. Only a separate win against table-equipped Astra would suggest additional benefit here.
* Diagnostic after scoring, outside the accuracy denominator. Append an explicit same-speaker departure one minute later, repeat the existing time, and change speakers in separate replays. Require a change link only on the first. Do not count a changed claim as evidence of falsehood.

This is a small, single-domain engineering challenge. The historical videos are external. The prompts and alterations are developer-generated. There are no independent natural interviews in this test.

## SHA-256 commitments

- key.json  828958bd615cc767536d3a0edc2dbc7b088726d79abf122c69a5254f214479c5
- wiki.html  2bc18ebbc13c1fab5243b17d2a1d8979aff9b3e9aa70aece474eef6ebd863066
- references.json  68e5b4dc14a997ae9683a3ded64aad2286f20537779fc6d2e5fc1407a371d92e
- blind/table.txt  28ccdf368751e746a134113acccc22a18e53fd604339d43fa9060c52e3b8360a
