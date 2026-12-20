# Archive Lab · 18 December 2026

[Get the single-file player](https://github.com/felipelobomotta-blip/lie-to-me/releases/download/v0.19.0/Lie-To-Me-Archive.html) or open `docs/gallery.html` in the extracted project. Use the three buttons per recording to jump to a curated listening point. The media is archival. The player replays precomputed measurements and never asks for capture permissions.

| Source | Original window | What the program returned |
| --- | --- | --- |
| [Kennedy at Rice University](https://commons.wikimedia.org/wiki/File:President_Kennedy%27s_Speech_at_Rice_University.ogv) · NASA Video | 09:02.100–09:22.900 | The segmented decoder found the repeated seven-word phrase in adjacent turns at 0.40 and 3.00 seconds. After the crowd response, the third repetition was split across two turns. |
| [Armstrong on the Moon](https://commons.wikimedia.org/wiki/File:Neil_Armstrong_small_step.wav) · Neil Armstrong / NASA | Full radio clip, about 24 seconds | The full-clip pass skipped the opening. The segmented pass returned words at 3.47 seconds, flagged that passage and later flagged “science leap.” Compare the full-clip “giant leap” with the source. There is no video. |
| [Reagan at the Brandenburg Gate](https://commons.wikimedia.org/wiki/File:Tear_down_this_wall.ogv) · White House / Miller Center | 11:20–12:04 | The first 302 frames had a usable face measurement. After the shot changed, none did. The full-clip decoder added a possible closing thanks during crowd noise. The segmented pass stopped after “wall.” |

A usable face means one face met geometry and tracking requirements. The camera can show someone other than the speaker. The cyan strip does not identify a person or establish who spoke. Individual pitch estimates may reflect competing voices, crowd noise, radio artifacts or octave errors.

## How the two transcripts differ

- The full pass uses the bundled English recordings, Whisper Small on CPU with int8 computation, beam size 5 and word timestamps. The media appear in [measurements.json](samples/measurements.json) as file names, SHA-256 digests, duration, measurements and recognized words. Each 40 ms sample stores estimated pitch in Hz or null, audio level in dBFS and, where available, eye-line tilt in degrees and lip gap as a percentage of eye span.
- The second pass uses the live 100 ms block segmenter with a 9-second limit, silence detection, beam size 2, voice activity detection and the production uncertainty rules. [Segmented output](samples/segmented.json) retains the warnings. Inputs are queued offline. This measures decoder behavior without real-time CPU contention.
- In the live decoder, adjacent identical sequences of 2–12 timed words can trigger a review marker. The maximum inter-turn gap is 800 ms, extended to 1.5 seconds for five words or more. Uncertain or untimed turns are excluded. The rule describes repeated text and cannot attribute a motive or establish speaker identity. These recordings informed development.

## Reproduction

After Setup.cmd, run these commands from the project root in PowerShell 7. Use a clean branch to keep the published reference data intact. Changes to the sampled media, models or machine can change recognition and timing.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B validation/gallery.py
& $py -B validation/archive_speech.py | Set-Content -Encoding utf8NoBOM docs/samples/segmented.json
& $py -B scripts/gallery.py
& $py -B scripts/gallery.py --standalone Lie-To-Me-Archive.html
& $py -B -m unittest discover -s tests
```

The gallery uses two 25 fps H.264/AAC excerpts and a mono AAC conversion of the radio clip. [Credits and licensing](../THIRD_PARTY.md)

## What the tests establish

The live review now marks specific uncertain words for replay. Its language rules flag uncertain numbers and negations for extra scrutiny. Try **Compare the live decoder** in the Armstrong recording and click **science**. The check does not change the original transcription.

English tests include four prompts and sixteen controls covering changes of speaker and location, corrections, uncertainty, ambiguous times and invalid clock values. The suite checks reference tones, synthetic noise, silence, geometry, blinks, repeated phrases, media integrity and camera cuts. A separate Portuguese media-rate replay processed 703 video frames and 300 audio blocks. It reported no missed audio blocks or delayed speech queue items. Review took 23.7 seconds and TalkNet scored 229 of 750 positions on that run. The clip has 750 output positions after resampling. Coverage varies with load.

The [Kōda demonstration](https://x.com/aimikoda/status/2131560823101546625) informed the choice to inspect repetition, pitch, tilt and lip movement. The [separate Astra comparison](astra.md) tests agreement with dataset labels. We have no annotated event reference for this demonstration. For a head-to-head test, freeze both systems, use identical consented recordings from held-out speakers, have independent reviewers mark observable events, and report event precision, recall, timing error and missing coverage separately. These measures do not validate inference of dishonesty or internal emotions.
