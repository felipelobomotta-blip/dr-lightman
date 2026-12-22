![Lie To Me. Replay the moment. Check the context.](docs/banner.svg)

[![Offline tests](https://github.com/felipelobomotta-blip/lie-to-me/actions/workflows/tests.yml/badge.svg)](https://github.com/felipelobomotta-blip/lie-to-me/actions/workflows/tests.yml) · [MIT](LICENSE) · [How we tested it](docs/evaluation.md) · [Privacy](SECURITY.md)

**[Live review with Codex, Claude Code or Antigravity](docs/live-review.md)** · [180 recordings](docs/recordings.md) · [Watch the live demo](docs/demo.md)

**What happens when a voice keeps talking but the camera cuts away?** Lie To Me lets you hear the words, inspect the face measurements and check the transcript against the recording. Audio, video and meaning checks run locally. Optional search sends keywords to external sources. Optional contextual review shares labeled text with a provider you choose.

**[↓ Try the Archive Lab](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.24.0/Lie-To-Me-Archive.html)** · **[↓ Download the project](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.24.0/Lie-To-Me-0.24.0.zip)** · [Watch the 34-second demo with audio](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.24.0/lightman-live.mp4)

Open the downloaded HTML in Chrome or Edge. The three recordings, transcripts and measurements are inside the file. No Python, microphone, camera or account required.

[![Archive Lab showing John F. Kennedy at Rice University, three listening points, an audio level plot, eye-line tilt, lip gap and a clickable transcript.](docs/archive.png)](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.24.0/Lie-To-Me-Archive.html)

## Review the conversation while it happens

In **Check facts & earlier answers**, select **Live review**. Label a question and the speaker's answers. Enable the reviewer, then assign a new answer to include the earlier context. The returned review identifies missing evidence and suggests a follow-up. Review starts off. Share only authorized speech.

| Client | How review works |
|---|---|
| Codex with ChatGPT | Automatically review newly assigned answers after opt-in. Up to six calls per capture. |
| Claude Code | Open the official client on Windows. Ask it to read the shared excerpt and return its review over MCP. |
| Antigravity | Connect the official CLI over MCP and request reviews from there. |

[Connect a client](docs/live-review.md) · [One-time text review](docs/plan.md) · [Privacy](SECURITY.md)

## A 53-hour archive and a timing problem

We processed 180 complete NASA video files and checked one numeric quote per file. Blind readers heard targeted audio windows. **Astra and the two-pass assisted system both matched 155/180 captions.** Readers flagged 121 windows as ambiguous or missing the target speech. A separate timing diagnostic recovered the expected number in 98/107 local transcripts after correction, up from 11. Fresh Astra readers matched all 107 corrected items.

[Read the comparison and limitations](docs/recordings.md) · [Replay the scores](validation/score_recordings.py)

## Does source search beat Astra?

**We saw a small lead on the second panel, with substantial uncertainty.** On 80 public interview statements, both GPT-6.3 Astra alone and Astra with Lie To Me scored 76/80. We then fixed a rule to retain the original answer when search returned nothing. On 80 additional statements from different speakers, Astra scored 71/80 and the assisted system scored 74/80. Four corrections and one new error are too few to establish superiority (paired p = .375).

These are factual ratings of text summaries. The local source checker abstained on all 160. Neither comparison measures intent or the accuracy of a webcam.

[Study, errors and limitations](docs/dialogue.md) · [Replay scores](validation/score_dialogue_panel.py) · [Earlier eight-claim video pilot](docs/interviews.md)

**Dialogue review** now checks for contradictions using a classifier trained on English conversations. In broader mode it caught 743 of 2,108 contradictions on DECODE, up from 403. False alerts rose from 59 to 94. Most contradictions were still missed. Public search is optional and off by default.

## What does a record add?

[See the evidence panel and reproduce both checks](docs/evidence.md). In the live transcript, open **Check facts & earlier answers**. Try the sample or load your own records. The local checker links changes to earlier answers by the same speaker and shows where the reference came from.

**The earlier controlled test was a tie.** Astra and Lie To Me both scored 19/19 on controlled launch-time statements paired with new NASA footage. Memory increased local lookup coverage from 9 to 19. The statements were written for the experiment.

On 1,328 real video transcripts from GroundLie360, the initial rules found no matches. A broader pass surfaced numbers for review in 282 transcripts. That measures coverage only. We have no evidence of improved lie detection.

## Does a personal voice baseline help?

**GPT-6.3 Astra and Lie To Me chose the same clip in all 48 pairs. Both got 42 right.** Each pair contains two statements from one unseen speaker. One carries a false label linked to a fact check. The task asks which one. It cannot establish intent or measure webcam accuracy.

The personalized model slightly reduced probability error. The uncertainty interval includes zero. Removing the local voice channel changed no final decisions. Select **All flags removed** to inspect the result without eight pairs flagged for speaker, media or editorial issues.

[![Interactive comparison with 48 speaker pairs showing matching decisions.](docs/benchmark.png)](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.24.0/Lie-To-Me-Benchmark.html)

**[↓ Open the offline comparison](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.24.0/Lie-To-Me-Benchmark.html)** · [Methods and limitations](docs/personal.md) · [Aggregate results](reports/personal-v20.json) · [Earlier Qwen study](docs/benchmark-vlm.md)

### In a live session

Use **Speaker baselines** under the transcript. Assign three clear answers to one speaker to compare the latest pitch and speaking pace with that person's earlier answers. Use **Start fresh** to discard the baseline. The app uses manual assignments and keeps live audio local.

## Can fusion beat Astra on new players?

We checked game footage against the cards each player was dealt. The models received four cropped frames, six seconds of audio and the surrounding dialogue. **Astra won the primary comparison.** Adaptive fusion corrected three Astra mistakes and introduced eight.

| Starting-card matches predicted correctly | Local model | GPT-6.3 Astra | Fixed fusion | Adaptive fusion |
| --- | ---: | ---: | ---: | ---: |
| Primary · 19 unseen players | 27/63 | 43/63 | 36/63 | 38/63 |
| Exploratory · 5 of 7 players seen before | 31/44 | 25/44 | 27/44 | 27/44 |

For the follow-up we also limited local corrections. This variant matched 26/44, one more than Astra. A constant majority guess would match 28. The smaller study has just three source recordings. The target is agreement with a recorded starting card. A mismatch alone cannot establish deliberate deception.

[Card study methods and limitations](docs/cards.md) · [Card study results](reports/cards-v19.json)

Select **New players** or **Follow-up** to compare false alerts and misses. The live webcam app stays local. These models are available for offline research only.

### Earlier experiments

[Trial and object-game study](docs/astra.md)

GPT-6.3 Astra matched **91 of 120** courtroom labels from transcripts alone and **103** with six frames and a short audio excerpt. A control that saw only the speaker’s role matched 90. The trial labels come from legal outcomes and supporting evidence. **They cannot verify each sentence.**

| Test | Dr. Lightman | GPT-6.3 Astra | Combined |
| --- | ---: | ---: | ---: |
| Trial clips · 120 | 77 (64.17%) | 103 (85.83%) | 99 (82.50%) |
| False alerts among 59 trial negatives | 16 | 9 | 10 |
| Object game · 25 descriptions, text and timing only | 12 (48%) | 12 (48%) | 14 (56%) |

The combination corrected ten Astra mistakes on trial clips and introduced fourteen. In the object game it beat a constant guess by one example. Both comparisons with Astra have uncertainty intervals spanning zero. These are offline research results. The live app never sends video to Astra.

Select **Object claims** to see what happens when the subject changes. Try **Single label** to keep only descriptions with one consistent annotation. In **Earlier Qwen study**, use **Allow abstention** to see how skipping difficult clips changes the score.

## Nine moments in three historic recordings

| Recording | Try this |
| --- | --- |
| [John F. Kennedy · 1962](https://commons.wikimedia.org/wiki/File:President_Kennedy%27s_Speech_at_Rice_University.ogv) | Compare **00:00**, **00:02.82** and **00:10.84**. The same phrase comes back three times. The detector links the first two. Listen to the crowd before the third. |
| [Neil Armstrong · 1969](https://commons.wikimedia.org/wiki/File:Neil_Armstrong_small_step.wav) | Play the opening transmission. The full-clip transcript starts at **00:14.90**. Expand **Compare the live decoder** to see what it recovered and which words it flagged. This example is audio only. |
| [Ronald Reagan · 1987](https://commons.wikimedia.org/wiki/File:Tear_down_this_wall.ogv) | Jump to **00:11.50**. Watch the face track stop at the cut. At **00:34.25**, listen through the applause and compare the two endings Whisper produced. |

Click a word to seek, listen at half speed or use the arrow keys on the timeline. The nine listening points are curated. The measurements and raw transcripts were computed locally. [Recording sources, outputs and limitations](docs/archive.md)

## From the webcam to a reviewable timeline

[![Six seconds of the interview replay with landmarks, pitch, review markers and automatic subtitles.](docs/live-preview.gif)](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.24.0/lightman-live.mp4)

The video above visualizes a real run on a public Brazilian interview played at **1×**. The lower transcript appears as the model returned it, including the delay. [Recording method](docs/demo.md)

**Windows x64 · Python 3.11 · CPU · No API key**

1. Extract the project ZIP. Open `index.html` for the archive, the Portuguese interview and a fictional comparison of two arrival times. Try changing the speaker or the location.
2. For live analysis, review the [model terms](THIRD_PARTY.md) and run [Setup.cmd](Setup.cmd) once with internet access. It installs pinned dependencies and verifies downloaded model files.
3. Open [Run Lie To Me.cmd](<Run Lie To Me.cmd>). Select **Try without camera** for a real-time replay. For your own session, get permission from everyone, select English or Portuguese and choose **Start capture**.
4. Keep one face in view. Select **Recalibrate face and voice** when the speaker changes. Stop and review up to **45 seconds**, or discard the session. Step through 40 ms intervals, compare clips and export notes or WebVTT captions.

**Check a word before comparing answers.** In the live review, choose **Show flagged only**. Click an amber word to hear it with surrounding audio. The reviewer can confirm the wording or correct it. Uncertain turns stay out of automatic comparisons. Try this in the Archive Lab with Armstrong’s “science leap” recognition error under **Compare the live decoder**.

The interface is in English. Original recordings retain their language. Whisper Small transcribes speech, MediaPipe estimates movement, TalkNet measures audiovisual synchrony and WeSpeaker groups similar voices. Verify the speakers before comparing answers. The app does not automatically save live recordings. Exports may contain sensitive information.

## How well does it work?

| Check | Result | Scope |
| --- | --- | --- |
| English comparison rules | 4 expected prompts and 0 unwanted prompts in 16 controls | 20 scripted development examples |
| Portuguese comparison rules | 12 expected prompts and 0 unwanted prompts in 28 controls | 40 scripted development examples |
| 30 MuPe excerpts | 80.12% → 30.40% word error rate | Portuguese development recordings, Tiny to Small with segmentation and filtering changes |
| Six later excerpts | 29.37% word error rate | New passages from the same interviews |
| 12 FLEURS sentences | 8.60% word error rate | Small external sample of read Portuguese |
| 120 courtroom clips in 32 case groups | 69.95% median balanced accuracy over ten partitions | Agreement with proxy labels using supplied transcripts and offline models. The role-only control reached 74.60%. |

Speech tests used recorded audio without camera load. Scripted examples cannot estimate a field false-positive rate. Courtroom labels cannot verify each statement. **The webcam app does not score people for deception or emotions.** [Evaluation details](docs/evaluation.md) · [Reproduce the checks](CONTRIBUTING.md)

## Why Lie To Me?

Inspired by *Lie to Me*, this independent project gives you a way to revisit a moment and ask a better question. A blink, pause, repeated phrase or pitch change can have many explanations. **No marker establishes honesty, guilt, intent, internal emotion or a diagnosis.** Never use these outputs to make decisions about people. The project has no affiliation with the series or its creators.

## Credits and license

Original software by [Felipe Lobo](https://github.com/felipelobomotta-blip), released under the [MIT License](LICENSE). The historical recordings are listed as public domain in the US. The Brazilian interview by Gustavo Alves Machado with Ana Beatriz Tuma and its adapted media are [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Complete credits and third-party terms](THIRD_PARTY.md)
