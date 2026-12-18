# Scope and credits

Original Lightman Studio code is released under the [MIT License](LICENSE) by Felipe Lobo. Independent terms apply to third-party components.

## Media included

[Uma conversa sobre ética na pesquisa e no jornalismo científico](https://commons.wikimedia.org/wiki/File%3AUma_conversa_sobre_%C3%A9tica_na_pesquisa_e_no_jornalismo_cient%C3%ADfico_-_Entrevista_com_Dra._Ana_Beatriz_Tuma.webm), Gustavo Alves Machado with Ana Beatriz Tuma. The 01:00–01:30 excerpt, conversion to 25 fps, annotations, derived waveform, [demo film](docs/lightman-live.mp4) and [animated preview](docs/live-preview.gif) are under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The viewer documents corrections and displays the original transcription. The film adds face and voice overlays, an automatic transcript, audio fades and credits. The preview is an excerpt of that film. No endorsement is implied.

## Code and weights

The adapted [TalkNet code](https://github.com/TaoRuijie/TalkNet-ASD/tree/6d6821479af485e251c4991487e40573b42181b4) retains its [MIT notice](src/lightman/talknet/LICENSE.md). Imports use local paths. Model weights are excluded from Git and the release ZIP. Setup explicitly downloads the assets in [scripts/models.py](scripts/models.py). Review source terms before redistribution or commercial use. A software license alone does not settle rights to model weights or training data.

- [Whisper Small converted for faster-whisper](https://huggingface.co/Systran/faster-whisper-small) for transcription.
- [MediaPipe face](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker) and [pose](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker) assets for landmarks.
- [WeSpeaker ResNet34 LM](https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM) for approximate voice grouping.
- [TalkNet research checkpoint](https://huggingface.co/AlekseyKorshuk/talknet-asd) for visible speech. Commercial rights have not been established. The installer checks the original checkpoint hash, uses restricted tensor loading and extracts the inference tensors to safetensors.

## Evaluation sources

[MuPe-Diversidades](https://github.com/nilc-nlp/MuPe-Diversidades) was used for local research. [Google FLEURS](https://huggingface.co/datasets/google/fleurs) was used for the external check. The repository includes only aggregate metrics, technical identifiers and counts from those corpora. It contains none of their recordings or reference transcripts.
