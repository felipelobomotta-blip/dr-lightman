"""Opt-in local installation. Pin remote revisions and verify before opening files."""

from pathlib import Path
import os
import hashlib
import argparse
import tempfile
import urllib.request
import shutil

MODELS = Path(__file__).resolve().parents[1] / "models"
MP = "https://storage.googleapis.com/mediapipe-models/"
HF = "https://huggingface.co/"
SMALL = (
    HF
    + "Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/"
)
FILES = {
    "face_landmarker.task": (
        MP + "face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
    ),
    "pose_landmarker_lite.task": (
        MP + "pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task",
        "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a",
    ),
    "speaker.onnx": (
        HF
        + "Wespeaker/wespeaker-voxceleb-resnet34-LM/resolve/f0c48c298fd835726c27956a5d617bad7115627e/voxceleb_resnet34_LM.onnx",
        "7bb2f06e9df17cdf1ef14ee8a15ab08ed28e8d0ef5054ee135741560df2ec068",
    ),
    "whisper-small/model.bin": (
        SMALL + "model.bin",
        "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
    ),
    "whisper-small/config.json": (
        SMALL + "config.json",
        "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
    ),
    "whisper-small/tokenizer.json": (
        SMALL + "tokenizer.json",
        "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    ),
    "whisper-small/vocabulary.txt": (
        SMALL + "vocabulary.txt",
        "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
    ),
    "pretrain_TalkSet.model": (
        HF
        + "AlekseyKorshuk/talknet-asd/resolve/a67cf01a10acdf5c3b56dcee865cab922d8e6b77/pretrain_TalkSet.model",
        "d985ddd07dca08864a28337726f5b7d91b6426bebc7327f0e9b21cf9ff1cc937",
    ),
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def install(fetch=False):
    for name, (url, expected) in FILES.items():
        path = MODELS / name
        convert = name.endswith(".model")
        target = MODELS / "talknet.safetensors" if convert else path
        if convert and target.exists() and not path.exists():
            # Accept an already converted file only if its digest is known.
            if (
                digest(target)
                == "3f7dc78c9dd8495b7d39415a6d3cc16c01d847c73e2d39f819c21f02b229b49c"
            ):
                continue
        if not path.exists():
            if not fetch:
                raise FileNotFoundError(
                    name + " missing. Run scripts/models.py --fetch"
                )
            print("Downloading", name, flush=True)
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=path.parent) as temp:
                staged = Path(temp) / "asset"
                with (
                    urllib.request.urlopen(url, timeout=120) as source,
                    staged.open("wb") as out,
                ):
                    shutil.copyfileobj(source, out)
                if digest(staged) != expected:
                    raise ValueError("Unexpected SHA-256 for " + name)
                os.replace(staged, path)
        if digest(path) != expected:
            raise ValueError("Checksum mismatch for " + name)
        if convert:
            import torch
            from safetensors.torch import save_file

            state = torch.load(str(path), map_location="cpu", weights_only=True)
            with tempfile.TemporaryDirectory(dir=MODELS) as temp:
                staged = Path(temp) / "talknet.safetensors"
                save_file(
                    {
                        k: v.contiguous()
                        for k, v in state.items()
                        if k.startswith(("model.", "lossAV."))
                    },
                    str(staged),
                )
                if target.exists() and digest(target) != digest(staged):
                    raise ValueError("Unexpected TalkNet conversion")
                if not target.exists():
                    os.replace(staged, target)
        print("OK", name, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fetch", action="store_true", help="Download the listed third-party assets"
    )
    install(parser.parse_args().fetch)
