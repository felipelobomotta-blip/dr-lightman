"""Revisão local de mídia. Intervalos em ms relativos ao áudio."""

from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "models"


def words_for(segment, aligned):
    """Preserva o texto. Tempo do trecho é último recurso, nunca inventa tempos individuais."""
    tokens = segment["text"].split()

    def matches(items):
        return [x["word"].strip() for x in items] == tokens

    native = segment.get("native", [])
    aligned = aligned if matches(aligned) else []
    native = native if matches(native) else []
    result = []
    previous = -1
    for i, token in enumerate(tokens):
        for source, items in (("WhisperX", aligned), ("Whisper", native)):
            if not items:
                continue
            item = items[i]
            if item.get("start") is None or item.get("end") is None:
                continue
            a, b = round(item["start"] * 1000), round(item["end"] * 1000)
            if (
                0 <= a < b
                and a >= previous
                and a >= round(segment["start"] * 1000) - 1
                and b <= round(segment["end"] * 1000) + 1
            ):
                result.append(dict(text=token, start_ms=a, end_ms=b, origin=source))
                previous = a
                break
        else:
            return [
                dict(
                    text=segment["text"],
                    start_ms=round(segment["start"] * 1000),
                    end_ms=round(segment["end"] * 1000),
                    origin="Trecho",
                )
            ]
    return result


def split_groups(groups):
    turns = []
    for words in groups:
        part = []
        for w in words:
            if part and (
                w["start_ms"] - part[-1]["end_ms"] >= 540
                or part[-1]["text"].endswith(("?", ".", "!"))
                or w["end_ms"] - part[0]["start_ms"] > 8500
            ):
                turns.append(make_turn(part))
                part = []
            part.append(w)
        if part:
            turns.append(make_turn(part))
    return turns


def make_turn(part):
    return dict(
        text=" ".join(w["text"] for w in part),
        words=part,
        start_ms=part[0]["start_ms"],
        end_ms=max(w["end_ms"] for w in part),
        voice="?",
        role="?",
    )


def voice_groups(audio, turns):
    """Uma hipótese por trecho. Não separa falas simultâneas."""
    import torch
    import onnxruntime as ort
    from torchaudio.compliance.kaldi import fbank
    from scipy.cluster.hierarchy import fcluster, linkage

    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    model = ort.InferenceSession(
        str(MODELS / "speaker.onnx"),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    vectors = []
    valid = []
    for i, t in enumerate(turns):
        if (i > 0 and t["start_ms"] < turns[i - 1]["end_ms"]) or (
            i + 1 < len(turns) and t["end_ms"] > turns[i + 1]["start_ms"]
        ):
            continue
        clip = audio[t["start_ms"] * 16 : t["end_ms"] * 16]
        if len(clip) < 11200 or np.max(np.abs(clip)) < 0.003:
            continue
        fb = fbank(
            torch.from_numpy(clip * 32768).unsqueeze(0),
            num_mel_bins=80,
            frame_length=25,
            frame_shift=10,
            sample_frequency=16000,
            dither=0,
        )
        x = (fb - fb.mean(dim=0)).unsqueeze(0).numpy()
        vec = model.run(None, {"feats": x})[0].flatten()
        if np.all(np.isfinite(vec)) and np.linalg.norm(vec) > 0:
            valid.append(t)
            vectors.append(vec)
    if not vectors:
        return
    labels = (
        fcluster(
            linkage(vectors, method="average", metric="cosine"),
            0.65,
            criterion="distance",
        )
        if len(vectors) > 1
        else [1]
    )
    mapping = {}
    for t, label in zip(valid, labels):
        t["voice"] = mapping.setdefault(label, str(len(mapping) + 1))


def bundle(audio, turns, engine):
    width = max(1, int(np.ceil(len(audio) / 1500)))
    peaks = np.max(
        np.abs(np.pad(audio, (0, (-len(audio)) % width))).reshape(-1, width), axis=1
    )
    return dict(
        version=12,
        duration=round(len(audio) / 16),
        peaks=np.rint(100 * peaks / max(0.001, float(peaks.max())))
        .astype(int)
        .tolist(),
        turns=turns,
        engine=engine,
        trace=[],
        video={"status": "Somente áudio"},
        warnings=[],
        pairs=[],
        demo=False,
    )
