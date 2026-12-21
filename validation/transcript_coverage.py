"""Out-of-domain coverage only. Never convert a video tag to a claim verdict."""
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lightman.evidence import parse, PRONOUNS
from lightman.numeric_claims import extract


def measure(path):
    csv.field_size_limit(20000000)
    extended = tagged_extended = 0
    seen = set()
    n = spoken = matched = segments = annotated = annotated_matched = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            video = row["video_id"]
            if not video or video in seen:
                raise ValueError("Missing or duplicate video")
            seen.add(video)
            n += 1
            text = row["video_transcript"].strip()
            if not text:
                continue
            spoken += 1
            phrases = re.split(r"(?<=[.!?])\s+|[\r\n]+", text)
            segments += len(phrases)
            # No speaker IDs. No pronoun resolution or history across sentences.
            eligible = any(
                fact and fact[0] not in PRONOUNS for fact in map(parse, phrases)
            )
            matched += int(eligible)
            candidate = eligible or bool(extract(text))
            extended += int(candidate)
            tagged_extended += int(
                candidate and "false_speech" in row["second_level_annotation"]
            )
            if "false_speech" in row["second_level_annotation"]:
                annotated += 1
                annotated_matched += int(eligible)
    return dict(
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        videos=n,
        with_review_candidate=extended,
        tagged_with_review_candidate=tagged_extended,
        with_transcript=spoken,
        segments=segments,
        matched_transcripts=matched,
        with_false_speech_tag=annotated,
        matched_transcripts_with_false_speech_tag=annotated_matched,
    )


if __name__ == "__main__":
    print(json.dumps(measure(Path(sys.argv[1])), indent=2))
