"""The language features used to produce the trial cache."""
import re
from typing import Dict
import numpy as np

FIRST_SG = {"i", "me", "my", "mine", "myself", "im", "ive", "id", "ill"}
FIRST_PL = {"we", "us", "our", "ours", "ourselves"}
THIRD_P = {"he", "him", "his", "she", "her", "hers", "they", "them", "their", "theirs"}
NEGATIONS = {
    "no",
    "not",
    "never",
    "nothing",
    "nobody",
    "none",
    "neither",
    "nowhere",
    "dont",
    "didnt",
    "wasnt",
    "werent",
    "cant",
    "cannot",
    "wont",
    "wouldnt",
    "couldnt",
    "shouldnt",
    "isnt",
    "arent",
    "havent",
    "hasnt",
    "hadnt",
}
HEDGES = {
    "maybe",
    "perhaps",
    "probably",
    "possibly",
    "might",
    "could",
    "guess",
    "suppose",
    "think",
    "believe",
    "sort",
    "kind",
    "basically",
    "around",
    "about",
    "approximately",
    "roughly",
    "apparently",
    "seem",
    "seemed",
}
CERTAINTY = {
    "always",
    "never",
    "definitely",
    "absolutely",
    "honestly",
    "swear",
    "truth",
    "clearly",
    "certainly",
    "totally",
    "completely",
    "obviously",
    "literally",
    "exact",
    "exactly",
    "promise",
}
FILLERS = {
    "um",
    "uh",
    "umm",
    "uhh",
    "er",
    "ah",
    "hm",
    "hmm",
    "well",
    "like",
    "know",
    "mean",
}
PERCEPTUAL = {
    "saw",
    "see",
    "seen",
    "look",
    "looked",
    "heard",
    "hear",
    "felt",
    "feel",
    "smell",
    "touch",
    "touched",
    "watched",
    "noticed",
    "sound",
    "voice",
    "light",
    "dark",
    "red",
    "blue",
    "loud",
    "quiet",
}
COGNITIVE = {
    "know",
    "knew",
    "think",
    "thought",
    "remember",
    "forgot",
    "realize",
    "realized",
    "understand",
    "decided",
    "wanted",
    "tried",
    "tried",
    "believe",
    "assume",
    "figured",
    "wondered",
}
SPATIAL_TEMP = {
    "before",
    "after",
    "then",
    "when",
    "while",
    "during",
    "until",
    "later",
    "earlier",
    "morning",
    "night",
    "afternoon",
    "minute",
    "minutes",
    "hour",
    "hours",
    "left",
    "right",
    "inside",
    "outside",
    "door",
    "room",
    "car",
    "house",
    "street",
    "floor",
    "table",
    "back",
    "front",
}
EMOTION_NEG = {
    "afraid",
    "scared",
    "angry",
    "mad",
    "upset",
    "sad",
    "hurt",
    "crying",
    "cry",
    "terrified",
    "nervous",
    "worried",
    "hate",
    "hated",
    "pain",
    "fear",
    "shocked",
    "horrible",
    "bad",
    "terrible",
}
EMOTION_POS = {
    "happy",
    "glad",
    "good",
    "great",
    "love",
    "loved",
    "nice",
    "fine",
    "safe",
    "calm",
    "relieved",
    "pleased",
    "wonderful",
}


def extract_psycholinguistic(text: str, duration_s: float) -> Dict[str, float]:
    clean = text.strip()
    raw_words = re.findall(r"[A-Za-z']+", clean.lower())
    words = [w.replace("'", "") for w in raw_words if w.replace("'", "")]
    n = max(1, len(words))
    sents = [s.strip() for s in re.split(r"[.!?]+", clean) if s.strip()]
    n_sents = max(1, len(sents))

    def ratio(vocab: set) -> float:
        return sum(1 for w in words if w in vocab) / n

    # Immediate repeats and repeated bigrams
    adj_rep = sum(1 for a, b in zip(words, words[1:]) if a == b)
    bigrams = list(zip(words, words[1:]))
    rep_bi = (len(bigrams) - len(set(bigrams))) / max(1, len(bigrams))
    long_words = sum(1 for w in words if len(w) >= 7) / n
    questions = clean.count("?")

    return {
        "txt_word_count": float(len(words)),
        "txt_wps": float(len(words) / max(0.5, duration_s)),
        "txt_avg_sent_len": float(len(words) / n_sents),
        "txt_ttr": float(len(set(words)) / n),
        "txt_long_word_ratio": float(long_words),
        "txt_first_sg": float(ratio(FIRST_SG)),
        "txt_first_pl": float(ratio(FIRST_PL)),
        "txt_third_p": float(ratio(THIRD_P)),
        "txt_pronoun_distancing": float(ratio(THIRD_P) - ratio(FIRST_SG)),
        "txt_negations": float(ratio(NEGATIONS)),
        "txt_hedges": float(ratio(HEDGES)),
        "txt_certainty": float(ratio(CERTAINTY)),
        "txt_fillers": float(ratio(FILLERS)),
        "txt_perceptual": float(ratio(PERCEPTUAL)),
        "txt_cognitive": float(ratio(COGNITIVE)),
        "txt_spatial_temp": float(ratio(SPATIAL_TEMP)),
        "txt_reality_monitoring": float(
            ratio(PERCEPTUAL) + ratio(SPATIAL_TEMP) - ratio(COGNITIVE)
        ),
        "txt_emo_neg": float(ratio(EMOTION_NEG)),
        "txt_emo_pos": float(ratio(EMOTION_POS)),
        "txt_adj_repeats": float(adj_rep),
        "txt_adj_repeat_rate": float(adj_rep / n),
        "txt_bigram_repeat_rate": float(rep_bi),
        "txt_questions": float(questions),
        "txt_avg_word_len": float(np.mean([len(w) for w in words])) if words else 0.0,
    }
