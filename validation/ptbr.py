"""Teste offline sobre o diretório versao-1 do MuPe-Diversidades. Só salva contagens."""

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path
import numpy as np


def words(text):
    text = unicodedata.normalize("NFC", text.casefold())
    text = re.sub(r"\(\(.*?\)\)", " ", text)
    return re.findall(r"[^\W_]+", text)


def distance(ref, hyp):
    row = list(range(len(hyp) + 1))
    for i, a in enumerate(ref, 1):
        prev, row = row, [i]
        for j, b in enumerate(hyp, 1):
            row.append(min(prev[j] + 1, row[-1] + 1, prev[j - 1] + int(a != b)))
    return row[-1]


def segments(grid):
    items = re.split(r"(?m)^\s*item \[\d+\]:", grid)
    clips = []
    for item in items:
        who = re.search(r'(?m)^\s*name = "TB-speaker (\d+)"', item)
        if who is None:
            continue
        for seg in re.split(r"intervals \[\d+\]:", item)[1:]:
            data = re.search(
                r'xmin = ([\d.]+)\s+xmax = ([\d.]+)\s+text = "(.*)"', seg, re.S
            )
            if data is None:
                raise ValueError("Intervalo TextGrid inválido")
            a, b, transcript = data.groups()
            if words(transcript):
                clips.append((float(a), float(b), who[1], transcript))
    if not clips:
        raise ValueError("Anotação sem falas")
    return sorted(clips)


def select(clips, start=0):
    # Fronteira mais próxima de 30s que não divida uma fala de outro participante.
    options = [
        b
        for _, b, _, _ in clips
        if b > start and not any(c + 1e-5 < b < d - 1e-5 for c, d, _, _ in clips)
    ]
    end = min(options, key=lambda x: abs(x - start - 30))
    chosen = [r for r in clips if r[0] >= start - 1e-5 and r[1] <= end + 1e-5]
    ref = words(" ".join(r[3] for r in chosen))
    if not ref:
        raise ValueError("Trecho sem referência")
    return end, ref, len(set(r[2] for r in chosen))


def summarize(rows):
    counts = np.array([[r["words"], r["auto"], r["pt"]] for r in rows])

    def estimate(x):
        return 100 * x[..., 1:] / x[..., 0, None]

    rates = estimate(counts.sum(axis=0))
    ix = np.random.default_rng(42).integers(0, len(rows), (5000, len(rows)))
    boot = estimate(counts[ix].sum(axis=1))
    return dict(
        stories=len(rows),
        states=len(set(r["id"][:2] for r in rows)),
        seconds=round(sum(r["duration"] for r in rows), 2),
        reference_words=int(counts[:, 0].sum()),
        errors_auto=int(counts[:, 1].sum()),
        errors_pt=int(counts[:, 2].sum()),
        wer_auto=round(rates[0], 2),
        wer_pt=round(rates[1], 2),
        auto_non_pt=sum(r["language"] != "pt" for r in rows),
        gain_pt_pp=round(rates[0] - rates[1], 2),
        gain_ci95=np.percentile(boot[:, 0] - boot[:, 1], [2.5, 97.5]).round(2).tolist(),
        pt_better=int((counts[:, 1] > counts[:, 2]).sum()),
        pt_worse=int((counts[:, 1] < counts[:, 2]).sum()),
    )


def run(folder, out):
    import faster_whisper
    from faster_whisper.audio import decode_audio

    model = faster_whisper.WhisperModel(
        "base", device="cpu", compute_type="int8", cpu_threads=3, local_files_only=True
    )
    rows = []
    files = sorted(folder.rglob("*_OUTPUT_revised.TextGrid"))
    if not files:
        raise ValueError("Forneça a versão 1 com WAV e TextGrid")
    for grid in files:
        sid = grid.name.split("_")[0]
        wav = grid.with_name(sid + ".wav")
        raw = grid.read_bytes()
        clips = segments(
            raw.decode(
                "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
            )
        )
        end, ref, speakers = select(clips)
        signal = decode_audio(str(wav), sampling_rate=16000)
        if len(signal) / 16000 < end - 0.1:
            raise ValueError("Áudio incompleto " + sid)
        item = dict(
            id=sid,
            duration=round(end, 4),
            words=len(ref),
            speakers=speakers,
            grid_sha256=hashlib.sha256(raw).hexdigest(),
            wav_sha256=hashlib.sha256(wav.read_bytes()).hexdigest(),
        )
        for mode in ["auto", "pt"]:
            chunks, info = model.transcribe(
                signal[: round(end * 16000)],
                language=None if mode == "auto" else mode,
                beam_size=1,
                vad_filter=True,
            )
            if mode == "auto":
                item["language"] = info.language
            hyp = words(" ".join(s.text for s in chunks))
            item[mode] = distance(ref, hyp)
            item[mode + "_words"] = len(hyp)
        rows.append(item)
        print(sid, len(rows), len(ref), item["auto"], item["pt"], flush=True)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Histórias duplicadas")
    result = dict(
        corpus="MuPe-Diversidades versao-1",
        model="base",
        engine=faster_whisper.__version__,
        summary=summarize(rows),
        rows=rows,
    )
    out.write_text(
        json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False),
        encoding="utf8",
    )
    print(result["summary"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--out", type=Path, default=Path("reports/validacao-ptbr.json"))
    args = p.parse_args()
    run(args.folder, args.out)
