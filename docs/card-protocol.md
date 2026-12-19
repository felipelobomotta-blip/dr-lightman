# Locked protocol · Starting card study

Model and packet commitment before the holdout Astra run

`f0a673ccf157df89f5abbbe69a8578a3b9f1f6fca1a8bf00cb2c5c48ced4b9ca`

Primary comparison is adaptive minus raw GPT-6.3 Astra accuracy in percentage points on all 63 eligible declarations. Predict a mismatch at 0.50 or higher. No tuning or exclusions based on results. The starting card is the reference, regardless of later swaps. Keep all trial predictions and report separate sensitivity excluding numbers flagged by the blinded reader for missing or incomplete target role words in the audio. If an answer is visible or media failed, stop for review before scoring.

Use the first eligible explicit past-tense role declaration per player and game, the five preceding turns, elapsed time, seating position, four cropped frames and six seconds of mono audio. Remove the score graphics. Three fresh GPT-6.3 Astra agents at medium effort receive ordered batches of 21. The model task is to estimate the probability from 0 to 100 that the stated starting role differs from the card initially seen. No answer key, outcome metadata, known episode recall, lookup, personal identification or quota. Both methods use the same packets. Reuse each raw Astra score for fusion.

The local arm combines a regularized dialogue model and a group audio and motion model. The gate learns from out-of-source local predictions on 71 development declarations plus independent Astra scores. Controls include local, fixed 72/28 and recalibrated Astra. The primary 95% percentile interval resamples source videos jointly across methods 10,000 times. Repeat by speaker as a sensitivity analysis. People recur across videos, so neither grouping captures all dependence. Report rates and uncertainty even when the candidate loses.

The split is new for this study. It is independent of the prior courtroom and object-description experiments. It is not an externally administered trial. The analyst inspected the format, sample footage including graphics and text while designing extraction. Only model readers are blind. Recognition from pretraining is possible.
