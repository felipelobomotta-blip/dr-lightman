# Lightman Studio

**Review an interview one moment at a time.** Jump to a change in voice, replay the surrounding words at half speed and check whether two answers refer to the same event. All inference runs on your machine.

[Português](README.pt-BR.md) · [Measurements](docs/evaluation.md) · [Privacy](SECURITY.md) · [Model and media credits](THIRD_PARTY.md)

![Thirty seconds from a public interview. Voice pitch rises at 7.28 s, the eye line tilts at 7.96 s, and a quiet interval starts at 19.52 s.](docs/preview.svg)

*Excerpt and waveform adapted from [Gustavo Alves Machado and Ana Beatriz Tuma](THIRD_PARTY.md) under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).*

## Try it in 30 seconds

1. Download and **extract** the project ZIP. Open [index.html](index.html) in your browser. No sign-in, model download or camera access is required for the demo.
2. Pick **Eye-line tilt**. The video opens at 7.96 seconds. Select **Rever a 0,5×** for slow motion, then **Ouvir contexto** to listen around that moment.
3. Return to the first page. Switch from **Same delivery** to **Different speaker**. The time difference remains, but the review prompt disappears.

The start page is bilingual. The interview, live controls and language rules are in Brazilian Portuguese. The standalone example uses precomputed results. Run `python start.py` with Python 3.11 to run the text rules locally without downloading models.

## Live review on Windows

Use **Windows x64 and Python 3.11**. A CPU is sufficient. Internet access is needed for setup. Review [third-party terms](THIRD_PARTY.md) before downloading model weights.

1. Run [Setup.cmd](Setup.cmd) once. It creates a virtual environment, installs pinned packages and verifies model files against SHA-256 digests.
2. Launch [Run Lightman.cmd](<Run Lightman.cmd>). Choose **Testar sem câmera** for a live-speed replay of the public interview.
3. For an authorized recording, choose the camera and microphone and select **Iniciar captura**. Let one person speak normally during calibration. Reset the reference after a speaker change.
4. Review the last 45 seconds or discard the session. The review supports synchronized audio and video, zoom, 40 ms stepping, A/B playback, notes and JSON or WebVTT export.

The live workflow uses MediaPipe, faster-whisper Small, TalkNet and WeSpeaker. Setup does not require an API key. Stop the local server with Ctrl+C.

## What the evidence supports

| Check | Result | Interpretation |
| --- | --- | --- |
| Segmented PT-BR speech, 30 reused MuPe excerpts | 80.12% → **30.40%** word error rate | Fewer word edits in all 30 files. Check numbers and names against audio. |
| Six later excerpts from the same interviews | **29.37%** word error rate | New windows, same recordings. |
| Twelve read sentences from FLEURS | **8.60%** word error rate | Small sample from a different task. |
| Scripted comparison cases | 7 → **0** unwanted matches in 28 controls, 12/12 differences retained | Development regressions. Real-world precision remains unknown. |

[Methods, raw counts and limitations](docs/evaluation.md) • [Run the checks](CONTRIBUTING.md)

**Scope.** A marker is a place to listen again. The software cannot determine honesty, intention, guilt, a person's internal emotional state or a diagnosis. Keep sensitive recordings private. Do not use these signals to make decisions about people.

## Project status

Local release candidate 0.15.0. The package contains the live studio, a public video example and controlled evaluations. The older experimental credibility classifier is excluded. See [distribution notes](THIRD_PARTY.md) before reuse.
