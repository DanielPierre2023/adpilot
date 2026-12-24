"""Constrained word timing from a local Romanian character CTC recognizer."""
import numpy as np

from ..video.captions import Word
from .ro_phones import sounds


def words(text, logits, alphabet, seconds):
    """The first column is blank and | marks a word break. Keep original spelling."""
    tokens = text.split()
    if (not tokens or len(text) > 2048 or not 0 < seconds <= 10 or logits.ndim != 2
            or not 1 <= len(logits) <= 2000 or logits.shape[1] != len(alphabet)
            or len(set(alphabet)) != len(alphabet) or not np.isfinite(logits).all()):
        raise ValueError("Invalid CTC input")
    symbols, owners = [0], [-1]
    for i, token in enumerate(tokens):
        sounds(token)  # Reject unsupported numbers and internal punctuation.
        t = token.lower().replace("ş", "ș").replace("ţ", "ț").strip(".,!?;:()„”«»")
        if t == "3":
            t = "trei"
        for c in ("|" if i else "") + t:
            if c not in alphabet[1:]:
                raise ValueError("Character outside model vocabulary")
            symbols.extend([alphabet.index(c), 0])
            owners.extend([-1 if c == "|" else i, -1])
    if len(symbols) > 701:
        raise ValueError("Transcript too long")
    states = np.arange(len(symbols))
    labels = np.array(symbols)
    skip = (states >= 2) & (labels != 0) & (labels != np.roll(labels, 2))
    score = np.full(len(states), -np.inf)
    score[0] = 0.
    back = []
    for row in logits:
        prev = np.pad(score, (2, 0), constant_values=-np.inf)
        choices = np.stack([score, prev[1:-1], np.where(skip, prev[:-2], -np.inf)])
        back.append(choices.argmax(0))
        score = choices.max(0) + row[labels]
    state = len(states)-2 + score[-2:].argmax()
    if not np.isfinite(score[state]):
        raise ValueError("Impossible CTC alignment")
    path = []
    for moves in reversed(back):
        path.append(state)
        state -= moves[state]
    path = np.array(path[::-1])
    # Reject forced labels with no acoustic support.
    winners = logits.argmax(1)
    for k in range(1, len(states), 2):
        if not np.any(winners[path == k] == labels[k]):
            raise ValueError("Unsupported transcript")
    scale = seconds/len(path)
    result = []
    for i, token in enumerate(tokens):
        ticks = np.flatnonzero(np.asarray(owners)[path] == i)
        result.append(Word(token, ticks[0]*scale, (ticks[-1]+1)*scale))
    return result
