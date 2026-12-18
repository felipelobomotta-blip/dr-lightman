# Inside the 34-second demo

[Download the MP4](https://raw.githubusercontent.com/felipelobomotta-blip/dr-lightman/main/docs/lightman-live.mp4) · [Download the project](https://github.com/felipelobomotta-blip/dr-lightman/archive/refs/heads/main.zip) · [Credits](../THIRD_PARTY.md)

The first 30 seconds follow an interview at normal speed. The final four seconds show credits. This is an English presentation of the live engine's output. The controls are in English. The source audio and verbatim transcript are in Brazilian Portuguese.

- The input is the same hash-checked public clip used by **Try without camera**. No microphone, desktop or private webcam footage was recorded.
- A local client started the live worker with `demo=True` and Whisper Small and sampled the same session state the web panel consumes. Model loading happened before the excerpt started.
- The renderer drew each recorded video frame with its own face points, face crops, pitch history, audio level markers and available transcript. At 25 fps, missing frame positions hold the preceding sample. The audio comes from the source with short fades at the edges.
- The text in the bottom panel is raw speech recognition. Its delay and spelling errors are preserved. Original subtitles inside the interview belong to the source video.

## Recorded run · 18 December 2026

The worker processed 747 images and 300 audio blocks with no reported queue loss. It returned the first two transcript segments at 13.12 seconds of media time. Five were ready at the last captured image. The review finished with eight. TalkNet produced scores for 532 of 750 review positions. These are coverage and throughput measurements, not accuracy figures.

The GIF shows six seconds starting at 11.8 seconds. Its purpose is to make the live output visible in the README before opening the full video. No adoption or engagement results have been measured.

To reproduce the processing on Windows after setup, run `.venv\Scripts\python.exe -B validation\realtime_smoke.py`. Counts and latency vary with the machine. To inspect the original moment interactively, open `index.html` and select a marker.

Adapted from the interview by Gustavo Alves Machado with Ana Beatriz Tuma, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Original file and changes](../THIRD_PARTY.md)
