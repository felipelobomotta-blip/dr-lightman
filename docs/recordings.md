# Does a second transcription improve numeric quote checking?

**No change in the primary comparison.** GPT-6.3 Astra alone and the same readings checked by Lie To Me both matched the publisher's number on 155 of 180 items (86.1%). The second pass resolved 56 cases and agreed with Astra on all of them. It abstained on 124. There were no corrected or introduced errors. Both the exact McNemar and date-block tests gave p = 1. With no disagreements, resampling gives a degenerate interval of zero. That does not establish equivalence.

The more important finding was a timing problem. Readers flagged 121 short windows as ambiguous or missing the requested speech. The remaining 59 decisions all matched the captions in both arms. Forced guesses can use sentence context and the plausibility of options, even when the relevant audio is missing. Neither percentage measures lie detection, truthfulness or the effectiveness of live CLI reviews.

[Registered comparison](recording-protocol.md) · [Asset IDs, timestamps and readings](../validation/recording-readings.json) · [Primary results](../reports/recordings-v24.json) · [Timing diagnostic](../reports/timing-v24.json)

## Source and unit of analysis

We searched the [NASA Image and Video Library](https://images.nasa.gov/) for interview videos. The [library API](https://images-api.nasa.gov/search?q=interview&media_type=video&page_size=100) returned 538 entries. The panel includes 180 different public video files across 157 catalog dates, totaling 53.07 hours. File hashes and catalog IDs are distinct. We excluded the earlier shuttle study's IDs. We could not exclude prior exposure during foundation model training.

The source is an archive of interview-related material, including in-flight questions, edited features, broadcasts with several exchanges and interviews embedded in larger programs. A complete publisher file is not necessarily an uncut interview. Search and title filters are imperfect. The recordings do not represent 180 independent speakers or cases with known intent. Prioritize the date-clustered sensitivity check when interpreting repeated broadcasts.

We used complete mobile renditions and publisher captions. The media scan checked audio and video streams and decoded keyframes and audio. We then decoded the complete selected files with FFmpeg as a separate integrity check. All 180 finished without decoder error messages, totaling 2,865,517 decoded frames. Each decoded end time was within one second of the container duration. One eligible caption was sampled per recording. **Blind readers heard short windows. They did not watch all 53 hours.** The two choices were the published integer and a constructed nearby alternative. No false statement was attributed to the interviewee.

Files became available in parallel. The first 37 cases, then 102 cumulative cases and ultimately 180 were locked in catalog order within successive available batches. One earlier index became available after a previous batch had closed. The committed manifest is authoritative for replication. The intended exclusions were based on metadata and some items contain additional material beyond the interview. The panel is a convenience sample.

## Blind review

Five isolated GPT-6.3 Astra readers at medium effort handled 36, 36, 28, 40 and 40 cases. They received the masked caption line, ordered choices and the recorded audio from three seconds before to three seconds after the cue. All windows could be played. Missing speech, silence, noise and ambiguity were kept. The primary flag is the reader's explicit ambiguity list. One additional item, 114, was described as a different sentence despite an audible number.

Local Whisper-small decoded the same excerpt and a second window beginning eleven seconds before the cue. It received neither options nor captions. We used faster-whisper on CUDA with int8_float16, English, beam size three, temperature zero and no previous-text conditioning. A second pass uses the same engine, so its errors can correlate with the first. The [numeric check](../src/lightman/quote.py) accepts only one shared option present without the alternate on both passes. It handles simple integers and a limited set of English number words. The combined decision falls back to the original reader otherwise. No CLI output contributed to the score.

## What happened after correcting time offsets?

The [separate diagnostic](recording-alignment.md) matched unique word sequences between local speech and the publisher transcript, excluding the target cue and digit tokens. It returned an offset for 107 recordings. We compared the original short window with a new window shifted to the estimated location and padded six seconds on both sides. Three fresh blind readers then listened to the shifted set. No original score was replaced.

| On the same 107 selected recordings | Original | Shifted and widened |
|---|---:|---:|
| Local single pass recovered the caption number without the alternate | 11 | 98 |
| Forced reader choices matching the caption | 87 | 107 |
| Reader ambiguity flags | 97 | 7 |

These results support checking timestamp alignment before interpreting a mismatch. The diagnostic was motivated by problems in this panel. It changed padding as well as timing, and readers differed. The follow-up was exploratory. There is no independent validation of the correction yet, and a match to a publisher caption is not a verified statement of fact.

## Replay

Run `python validation/score_recordings.py` to replay the primary and diagnostic counts offline. The scorer retains every original case. Source media and transcripts are excluded from the release.

To verify an individual item, look up its asset ID in the manifest. Use the [NASA API instructions](https://images.nasa.gov/docs/images.nasa.gov_api_docs.pdf) to obtain its mobile MP4 and caption file. With FFmpeg on PATH, the optional local Whisper-small model installed and Python 3.11, run `python validation/check_recording.py 1 recording.mp4 --captions recording.srt` for item 1. Add `--cpu` on a CPU-only machine. Hardware, conversions, model versions and revised publisher assets can affect results. The script checks the video digest first. It does not call a hosted model.
