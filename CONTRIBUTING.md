# Reproduce a finding

Use Python 3.11 and a clean working copy. Run Setup.cmd for the live models. To run only automated tests, install numpy, opencv-contrib-python and av at the versions in requirements.txt.

```powershell
python -B -m unittest discover -s tests
python -B validation/pairs.py
python -B validation/compare_asr.py
```

The following checks require the full installation. Use the virtual environment interpreter. The public clip replay never opens physical devices.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B scripts/models.py
& $py -B validation/realtime_smoke.py
& $py -B validation/stream_wer.py "path-to-mupe-v1" --out local-small.json
& $py -B validation/stream_wer.py "path-to-mupe-v1" --later --out local-later.json
& $py -B validation/external.py --out local-fleurs.json
```

The last command streams part of a pinned FLEURS archive over HTTPS. The older Tiny counts are archived. Running the current pipeline with a different checkpoint would not reconstruct the old segmenter.

For a behavior change, add one case that should produce a review prompt and one nearby case where the system should abstain. Describe limitations, settings and denominators. Keep third-party model files, private recordings and test transcripts out of Git. Use [the protocol](docs/protocol.md) to distinguish a regression test from independent evaluation.

See [Archive Lab](docs/archive.md) to rebuild the English recordings, transcripts and single-file demo.

## Research explorer

Run `python -B scripts/benchmark.py` to refresh the offline explorer from [aggregate results](reports/courtroom-v17.json). The [study notes](docs/benchmark-vlm.md) explain fold isolation, optional inputs and limitations. Never include case metadata, faces, transcripts, model weights or individual predictions in a contribution.
