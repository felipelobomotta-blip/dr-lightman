# Scope and credits

Original Lie To Me code is released under the [MIT License](LICENSE) by Felipe Lobo. Independent terms apply to third-party components.

## Historic recordings

The source pages identify these works as public domain in the United States. Check the rules in your jurisdiction. No affiliation or endorsement is implied. The archive includes unaltered speech, cuts, format conversion, derived measurements, automatic transcripts and a screenshot from the Kennedy recording.

- [President Kennedy’s Speech at Rice University](https://commons.wikimedia.org/wiki/File:President_Kennedy%27s_Speech_at_Rice_University.ogv) · NASA Video, 12 September 1962. Excerpt 09:02.100–09:22.900, H.264 at 25 fps with AAC audio.
- [Neil Armstrong small step](https://commons.wikimedia.org/wiki/File:Neil_Armstrong_small_step.wav) · Neil Armstrong / NASA, 20 July 1969. Full recording converted to mono AAC.
- [Tear down this wall](https://commons.wikimedia.org/wiki/File:Tear_down_this_wall.ogv) · White House / Miller Center, 12 June 1987. Excerpt 11:20–12:04, H.264 at 25 fps with AAC audio.

## Brazilian interview

[Uma conversa sobre ética na pesquisa e no jornalismo científico](https://commons.wikimedia.org/wiki/File%3AUma_conversa_sobre_%C3%A9tica_na_pesquisa_e_no_jornalismo_cient%C3%ADfico_-_Entrevista_com_Dra._Ana_Beatriz_Tuma.webm), Gustavo Alves Machado with Ana Beatriz Tuma. The 01:00–01:30 excerpt, conversion to 25 fps, annotations, derived waveform, [demo film](docs/lightman-live.mp4) and [animated preview](docs/live-preview.gif) are under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The viewer documents corrections and displays the original transcription. The film adds face and voice overlays, an automatic transcript, audio fades and credits. The preview is an excerpt of that film. No endorsement is implied.

## Code and weights

The adapted [TalkNet code](https://github.com/TaoRuijie/TalkNet-ASD/tree/6d6821479af485e251c4991487e40573b42181b4) retains its [MIT notice](src/lightman/talknet/LICENSE.md). Imports use local paths. Model weights are excluded from Git and the release ZIP. Setup explicitly downloads the assets in [scripts/models.py](scripts/models.py). Review source terms before redistribution or commercial use. A software license alone does not settle rights to model weights or training data.

- [Whisper Small converted for faster-whisper](https://huggingface.co/Systran/faster-whisper-small) for transcription.
- [MediaPipe face](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker) and [pose](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker) assets for landmarks.
- [WeSpeaker ResNet34 LM](https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM) for approximate voice grouping.
- [TalkNet research checkpoint](https://huggingface.co/AlekseyKorshuk/talknet-asd) for visible speech. Commercial rights have not been established. The installer checks the original checkpoint hash, uses restricted tensor loading and extracts the inference tensors to safetensors.

## Evaluation sources

[MuPe-Diversidades](https://github.com/nilc-nlp/MuPe-Diversidades) was used for local research. [Google FLEURS](https://huggingface.co/datasets/google/fleurs) was used for the external check. The repository includes only aggregate metrics, technical identifiers and counts from those corpora. It contains none of their recordings or reference transcripts.

## Optional semantic comparisons

Setup downloads two SHA-256 checked files from [ONNX Community's quantized export](https://huggingface.co/onnx-community/multilingual-MiniLMv2-L6-mnli-xnli-ONNX/tree/ca5daf3d11b6c4b3143b1f4602a2edfb64c3ad7e) of [Moritz Laurer's multilingual MiniLMv2 L6 MNLI XNLI model](https://huggingface.co/MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli). The base model card lists MIT. Files are external and not bundled with this project. [DECODE](https://parl.ai/projects/contradiction/) is a separate research benchmark. No dialogues are included.

[FactCheck.org](https://www.factcheck.org/) and [Wikipedia](https://www.wikipedia.org/) retain their respective terms. Follow the original links for context and attribution. Interview media credits and primary references are in the [interview study](docs/interviews.md).

## Dialogue review and plan access

The included classifier coefficients were trained on DECODE. LIAR2 and BEIR SciFact were used for research evaluation. The [study](docs/dialogue.md) links the original datasets and metrics. Their respective source terms still apply. No source articles, LIAR2 transcripts or DECODE dialogues are bundled.

The optional [Codex CLI](https://github.com/openai/codex) is supplied by the user. Account and plan terms apply. No provider client or credential is distributed here.

## Interview recording audit

Source IDs refer to the [NASA Image and Video Library](https://images.nasa.gov/). Use of source media remains subject to [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/). The recording study distributes measurements, choices and identifiers only. No NASA endorsement is implied. Claude Code and Antigravity are optional user-installed clients. Their own authentication, plan limits and privacy rules apply.
