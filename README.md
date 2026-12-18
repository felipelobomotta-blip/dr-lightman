# Lightman Studio

**Find a moment in an interview. Hear what came before it.** Lightman puts speech, face movement and the original recording on one timeline. It runs locally on a CPU.

[![Offline tests](https://github.com/felipelobomotta-blip/lightman-studio/actions/workflows/tests.yml/badge.svg)](https://github.com/felipelobomotta-blip/lightman-studio/actions/workflows/tests.yml) &nbsp; [Português](README.pt-BR.md) · [Evaluation](docs/evaluation.md) · [MIT](LICENSE)

[![Six seconds from the live replay. Eye and lip landmarks follow the speaker while the pitch curve, review markers and Portuguese transcript update.](docs/live-preview.gif)](https://raw.githubusercontent.com/felipelobomotta-blip/lightman-studio/main/docs/lightman-live.mp4)

**[▶ Full video with sound · 34 s · MP4](https://raw.githubusercontent.com/felipelobomotta-blip/lightman-studio/main/docs/lightman-live.mp4)** &nbsp; · &nbsp; **[Download the offline demo](https://github.com/felipelobomotta-blip/lightman-studio/archive/refs/heads/main.zip)** &nbsp; · &nbsp; [Video credits](THIRD_PARTY.md)

The film visualizes a real run on a public interview at 1× speed. The presenter’s original captions are inside the video. The text below it is the model’s output, shown when it arrived. [How the demo was recorded](docs/demo.md)

## Try it before installing anything

Download the ZIP, extract it and open **`index.html`**. Choose **Watch the live demo with sound** to play the film in your browser. The interactive example works offline without a camera, microphone or account.

| Try this | What to look for |
| --- | --- |
| Select **Eye-line tilt** | The video opens at **00:07.960**. Choose **Rever a 0,5×** for slow motion and **Ouvir contexto** to listen around the marker. |
| Compare **08:30** with **09:30** | Two answers give different arrival times. Switch to **Different speaker** or **Different place** and the review prompt disappears. |
| Open the transcript | Check a word against the audio. The public example keeps the original recognition output alongside three corrections. |

The landing page is in English and Portuguese. The interview, studio controls and text comparison rules are in **Brazilian Portuguese**. The standalone time comparison uses prepared examples. To run the rules locally, use `python start.py` with Python 3.11.

## Run the live studio

**Windows x64 · Python 3.11 · CPU · no API key**

1. Review the [model sources and terms](THIRD_PARTY.md). Run [Setup.cmd](Setup.cmd) once with internet access. It creates an isolated environment, installs pinned packages and verifies model files with SHA-256.
2. Open [Run Lightman.cmd](<Run Lightman.cmd>). Click **Testar sem câmera** to process the public interview at playback speed. For your own session, get permission from everyone involved and click **Iniciar captura**.
3. Keep one face in view and speak naturally. Select **Recalibrar rosto e voz** when the speaker changes. Confirm who spoke before comparing answers.
4. Stop and review up to **45 seconds**, or discard the session. Zoom in, step through 40 ms intervals, compare A/B clips and export notes or WebVTT captions. Close the browser tab and stop the server with Ctrl+C.

The live engine combines MediaPipe landmarks, Whisper Small transcription, TalkNet audiovisual synchrony and approximate WeSpeaker voice groups. The app does not automatically save live recordings. Exports can contain sensitive data. [Privacy notes](SECURITY.md)

## How well does it work?

| Check | Result | What was measured |
| --- | --- | --- |
| 30 MuPe development excerpts | **80.12% → 30.40%** word error rate | Fewer edits in all 30 recordings after switching from Tiny, changing segmentation and filtering implausible output. |
| Six later excerpts | **29.37%** word error rate | Different passages from the same interviews. |
| 12 FLEURS sentences | **8.60%** word error rate | A small external sample of read speech. |
| 40 fictional comparison cases | **7 → 0** unwanted prompts in 28 controls | All 12 expected differences were retained. These cases were used during development. |

The speech tests used recorded audio without camera load. The text controls do not estimate a real-world false-positive rate. Check names, numbers and speaker assignments against the recording. [Method and limitations](docs/evaluation.md) · [Reproduce the checks](CONTRIBUTING.md)

**A marker means “listen here.”** Lightman cannot determine honesty, intent, guilt, a person's internal emotional state or a diagnosis. Do not use it to make decisions about people.

## License and credits

Original code by [Felipe Lobo](https://github.com/felipelobomotta-blip) under the [MIT License](LICENSE). Interview by Gustavo Alves Machado with Ana Beatriz Tuma. The adapted excerpt, waveform, GIF and demonstration video are [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source, changes and independent model terms](THIRD_PARTY.md)
