"""Exploratory time correction from the previous local transcript, with no target numbers."""

from difflib import SequenceMatcher
import re


def words(text):
    return re.findall(r"[a-z]+", text.lower())


def offset(cues, local_text, start, end, duration):
    """Estimate seconds to add to a publisher cue, using a unique phrase anchor."""
    local = words(local_text)
    # Remove all written numbers and mask the entire target cue before matching.
    track = [
        (at, word) for at, stop, line in cues if at != start for word in words(line)
    ]
    reference = [w for _, w in track]
    m = SequenceMatcher(None, local, reference, autojunk=False).find_longest_match()
    if m.size < 5:
        return None
    phrase = reference[m.b : m.b + m.size]
    if (
        sum(
            reference[j : j + m.size] == phrase
            for j in range(len(reference) - m.size + 1)
        )
        != 1
    ):
        return None
    left = max(0, start - 11)
    estimated = left + (end + 3 - left) * (m.a + m.size / 2) / len(local)
    caption = (track[m.b][0] + track[m.b + m.size - 1][0]) / 2
    delta = round(estimated - caption, 2)
    if not (4 <= abs(delta) <= 180 and start + delta > 1 and end + delta < duration):
        return None
    return delta
