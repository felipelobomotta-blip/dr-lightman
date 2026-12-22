# Interview comparison and dialogue model · frozen design

22 December 2026. Exploratory research. No model readings were available when the 80 interview items and scoring rules were fixed.

* Use the published LIAR2 test and validation CSV files at revision 12ad1a68e4256d0fab1701396e18873393cdc248. The [selector](../validation/interview_panel.py) fixes the inclusion rules, excluded subjects, seed and order. Exclude previous POLLY speaker names and earlier pilot participants. Keep one date and one name per item. Use 40 True (5) and 40 False (1) editorial ratings. No partial grades. The archived table contains claims from interviews, not complete conversations or video. Speaker novelty is relative to our named panels. Prior foundation model exposure cannot be ruled out.
* The private key SHA-256 is 9b7f93aff037303996bea5033c58dbd6aba73f95078a8afe27a33dc1947a95ae. Claims, speaker, date and context are identical between arms. Neither arm sees labels, item IDs from the publisher, justifications, speaker accuracy history or predictions from another reader. Corpus split and imbalance within packets stay hidden.
* Use fresh blind GPT-6.3 Astra readers at medium effort. One reads batches 0 and 1, one reads 2 and 3, per condition. No outside searches. Each supplies integer probabilities of the False label. At least 50 means False. Assistance adds up to three relevant passages returned by the program. Use the same decision rule in both arms, with no tuning or dropping disagreements. Block explicit mentions of the labeling outlet and post hoc matching fact checks from that outlet. The online search is retrospective. Sources can be published after the statement. Never read any target justification for retrieval.
* Primary outcome is the difference in correct decisions, paired by interview. Report discordant wins and losses, two-sided exact McNemar p, a paired seeded 95% percentile bootstrap interval and both error counts. Claim superiority only for positive direction, p below .05 and interval above zero. This is one small panel with possible topical and reader dependence. Also report Brier error, share with assistance and local abstentions. Local coverage requires two matching directional NLI signals on distinct hosts and no opposition. No estimate of an individual's intent.
* The dialogue classifier is a separate supervised experiment. Use DECODE train only for weights, dev to set empirical false-positive budgets of 1% and 5%. Evaluate final-turn alerts on the full main test and human–bot split. Both test splits have been examined in the previous release. Changes on these splits are regression comparisons. No LIAR2 label trains the dialogue model. Single quotes do not have an earlier dialogue to compare.

Blind input commitments in order

```
40f0a213ede8fc6a90faf5515d989c64fdb46c70f93a7ab3302eee53212c1b8a
d6625d0650bbc7a988351e05d82c7201a4f42d973d2a6d20705eeb5a2c1e340f
a3677173f57bd4d0f356db116e413f538aaac9ffb63873b121bc3d1a7bab124d
d010c5bd1ed3008b64949326357182b2b12a8da3cd40578f2aa3cd3eff431700
```
