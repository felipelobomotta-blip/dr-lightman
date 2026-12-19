![Dr. Lightman. Replay the moment. Check the context.](docs/banner.svg)

[![Offline tests](https://github.com/felipelobomotta-blip/dr-lightman/actions/workflows/tests.yml/badge.svg)](https://github.com/felipelobomotta-blip/dr-lightman/actions/workflows/tests.yml) · [MIT](LICENSE) · [How we tested it](docs/evaluation.md) · [Privacy](SECURITY.md)

**What happens when a voice keeps talking but the camera cuts away?** Dr. Lightman lets you hear the words, inspect the face measurements and check the transcript against the recording. Everything runs on your computer.

**[↓ Try the Archive Lab](https://github.com/felipelobomotta-blip/dr-lightman/releases/download/v0.17.0/Dr-Lightman-Archive.html)** · **[↓ Download the project](https://github.com/felipelobomotta-blip/dr-lightman/releases/download/v0.17.0/Dr-Lightman-0.17.0.zip)** · [Watch the 34-second demo with audio](https://github.com/felipelobomotta-blip/dr-lightman/releases/download/v0.17.0/lightman-live.mp4)

Open the downloaded HTML in Chrome or Edge. The three recordings, transcripts and measurements are inside the file. No Python, microphone, camera or account required.

[![Archive Lab showing John F. Kennedy at Rice University, three listening points, an audio level plot, eye-line tilt, lip gap and a clickable transcript.](docs/archive.png)](https://github.com/felipelobomotta-blip/dr-lightman/releases/download/v0.17.0/Dr-Lightman-Archive.html)

## Nine moments in three historic recordings

| Recording | Try this |
| --- | --- |
| [John F. Kennedy · 1962](https://commons.wikimedia.org/wiki/File:President_Kennedy%27s_Speech_at_Rice_University.ogv) | Compare **00:00**, **00:02.82** and **00:10.84**. The same phrase comes back three times. The detector links the first two. Listen to the crowd before the third. |
| [Neil Armstrong · 1969](https://commons.wikimedia.org/wiki/File:Neil_Armstrong_small_step.wav) | Play the opening transmission. The full-clip transcript starts at **00:14.90**. Expand **Compare the live decoder** to see what it recovered and which words it flagged. This example is audio only. |
| [Ronald Reagan · 1987](https://commons.wikimedia.org/wiki/File:Tear_down_this_wall.ogv) | Jump to **00:11.50**. Watch the face track stop at the cut. At **00:34.25**, listen through the applause and compare the two endings Whisper produced. |

Click a word to seek, listen at half speed or use the arrow keys on the timeline. The nine listening points are curated. The measurements and raw transcripts were computed locally. [Recording sources, outputs and limitations](docs/archive.md)

## Can a shortcut beat a multimodal model?

**90 correct answers without seeing a single frame.** On one grouped split of 120 courtroom clips, a control using only the speaker’s role matched 90 reference labels. The combined system matched 81. The role control also raised 29 false alerts. What did the dataset reward?

[![Interactive benchmark showing all 120 clips as squares grouped by correct decisions, false alerts, missed positives and abstentions.](docs/benchmark.png)](https://github.com/felipelobomotta-blip/dr-lightman/releases/download/v0.17.0/Dr-Lightman-Benchmark.html)

**[↓ Open the offline benchmark](https://github.com/felipelobomotta-blip/dr-lightman/releases/download/v0.17.0/Dr-Lightman-Benchmark.html)** · [Methods, failure cases and uncertainty](docs/benchmark-vlm.md) · [Aggregate data](reports/courtroom-v17.json)

Try **Fewer alerts** and count what gets missed. Then select **Allow abstention** and move the slider. Watch how the apparent accuracy rises as more clips disappear from the denominator. The archive contains public historical examples. The benchmark contains aggregate counts only.

## From the webcam to a reviewable timeline

[![Six seconds of the interview replay with landmarks, pitch, review markers and automatic subtitles.](docs/live-preview.gif)](https://github.com/felipelobomotta-blip/dr-lightman/releases/download/v0.17.0/lightman-live.mp4)

The video above visualizes a real run on a public Brazilian interview played at **1×**. The lower transcript appears as the model returned it, including the delay. [Recording method](docs/demo.md)

**Windows x64 · Python 3.11 · CPU · No API key**

1. Extract the project ZIP. Open `index.html` for the archive, the Portuguese interview and a fictional comparison of two arrival times. Try changing the speaker or the location.
2. For live analysis, review the [model terms](THIRD_PARTY.md) and run [Setup.cmd](Setup.cmd) once with internet access. It installs pinned dependencies and verifies downloaded model files.
3. Open [Run Lightman.cmd](<Run Lightman.cmd>). Select **Try without camera** for a real-time replay. For your own session, get permission from everyone, select English or Portuguese and choose **Start capture**.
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

Speech tests used recorded audio without camera load. Scripted examples cannot estimate a field false-positive rate. Courtroom labels cannot verify each statement. **The webcam app does not score people for deception or emotions.** No Astra comparison has been run. [Evaluation details](docs/evaluation.md) · [Reproduce the checks](CONTRIBUTING.md)

## Why Dr. Lightman?

Inspired by *Lie to Me*, this independent project gives you a way to revisit a moment and ask a better question. A blink, pause, repeated phrase or pitch change can have many explanations. **No marker establishes honesty, guilt, intent, internal emotion or a diagnosis.** Never use these outputs to make decisions about people. The project has no affiliation with the series or its creators.

## Credits and license

Original software by [Felipe Lobo](https://github.com/felipelobomotta-blip), released under the [MIT License](LICENSE). The historical recordings are listed as public domain in the US. The Brazilian interview by Gustavo Alves Machado with Ana Beatriz Tuma and its adapted media are [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Complete credits and third-party terms](THIRD_PARTY.md)
