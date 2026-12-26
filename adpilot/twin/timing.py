"""Estimate word boundaries from local narration. No transcription or network calls."""
import re
import subprocess

from ..video.assemble import ffmpeg_exe
from ..video.captions import Word, norm_text


def _ro_pause_activity(active, levels, threshold):
    """Keep faint, isolated peaks from splitting a 160 ms phrase pause.

    The peak in a 20 ms bin can pick up a breath. Only discount interior
    bursts up to 80 ms with at least 40 ms of quiet on each side between
    stronger runs. Preserve soft attacks attached to speech and both edges.
    """
    starts = [0] + [k for k in range(1, len(active)) if active[k] - active[k - 1] >= 3]
    starts.append(len(active))
    clean = []
    for left, right in zip(starts, starts[1:]):
        if (left and right < len(active)
                and active[right] - active[left - 1] >= 9
                and active[right - 1] - active[left] < 4
                and max(levels[i] for i in active[left:right]) < 2 * threshold
                and max(levels[i] for i in active[max(0, left-8):left]) >= 4 * threshold
                and max(levels[i] for i in active[right:right+8]) >= 4 * threshold):
            continue
        clean.extend(active[left:right])
    return clean


def _pause_map(tokens, active, prefix):
    """Match the whole sequence of breath groups, allowing unpunctuated breaks.

    A bounded beam avoids quadratic work for long scripts. Keep a single cut
    per gap, penalize implausible local speaking rates and skipped punctuation.
    """
    n, size = len(tokens), len(active)
    gaps = [k for k in range(2, size-1) if active[k]-active[k-1] >= 9]
    if not gaps or n < 2:
        return {0: 0, n: size}
    marks = [0]
    for word in tokens:
        marks.append(marks[-1] + int(bool(re.search(r'[.!?,;:…][)”"]*$', word))))
    rate = size / prefix[-1]
    # (word, frame) -> (cost, linked list of boundaries)
    paths = {(0, 0): (0., None)}
    for k in gaps + [size]:
        final = k == size
        pause = 0 if final else active[k]-active[k-1]-1
        candidates = {}
        for (i, start), (cost, path) in paths.items():
            if not final:
                candidates[i, start] = (cost + min(20., pause/4), path)
            elapsed = k-start
            low = n if final else max(i+1, n-(size-k)//2)
            high = min(n if final else n-1, i+elapsed//2)
            for j in range(low, high+1):
                expected = (prefix[j]-prefix[i])*rate
                if not final and expected > elapsed*2+10:
                    break
                error = (elapsed-expected) / (5 + .21*expected)
                score = cost + error**2 + 2.5*(marks[j-1]-marks[i])
                if not final and marks[j] == marks[j-1]:
                    score += 3.2
                if score < candidates.get((j, k), (float("inf"),))[0]:
                    candidates[j, k] = (score, (j, k, path))
        paths = dict(sorted(candidates.items(), key=lambda item: item[1][0])[:24])
    anchors = {0: 0, n: size}
    node = paths.get((n, size), (0, None))[1]
    while node:
        i, k, node = node
        anchors[i] = k
    return anchors


def _snap_ro_numbers(tokens, active, cuts, levels, threshold):
    """Keep the previous vowel lit until a clear stop before a Romanian number."""
    for i, token in enumerate(tokens[1:], 1):
        # Restrict to the measured /t/ in trei. Exclude decimals and ordinals.
        if not re.fullmatch(r"3[.!?,;:]?", token) or not re.fullmatch(
                r"[^\W\d_]+[aeiouăîâ]", tokens[i-1].casefold()):
            continue
        start, end = cuts[i], cuts[i+1]
        if active[start] - active[start-1] > 1:
            continue  # already anchored to a pause
        candidates = []
        for k in range(start+1, min(start+11, end-4)):
            gap = active[k] - active[k-1] - 1
            # A drawn-out name can push a final numeral past the normal
            # 200 ms search window. Allow up to 200 ms of *additional* quiet
            # only if the release is sustained and no later word can claim it.
            terminal = (i == len(tokens) - 1 and 2 <= gap <= 10
                        and end - k >= 8 and active[k+7] - active[k] == 7)
            if not terminal and (gap >= 8 or active[k] - active[start] > 10):
                break
            if gap < 2 or active[k+4] - active[k] != 4:
                continue
            if max(levels[active[k]:active[k]+3]) >= 4 * threshold:
                candidates.append(k)
        if len(candidates) == 1:
            cuts[i] = candidates[0]


def _snap_ro_lip_stops(tokens, active, cuts, levels, threshold):
    """Use a clear release between adjacent Romanian lip stops, e.g. plimb prin.

    Voiced-frame weights can end a long nasal too soon. Keep measured pauses
    intact and never choose between multiple possible releases.
    """
    for i in range(1, len(tokens)):
        if not (tokens[i - 1].casefold().endswith(("p", "b"))
                and re.match(r"[pb][^\W\d_]", tokens[i].casefold())):
            continue
        left, start, end = cuts[i - 1:i + 2]
        if active[start] - active[start - 1] > 1:
            continue
        choices = []
        for k in range(max(left + 4, start - 10), min(end - 4, start + 11)):
            gap = active[k] - active[k - 1] - 1
            # The interpolated cut counts voiced bins. A forward search may
            # cross the closure itself after up to 200 ms of continuous voice.
            # Never extend across a second interruption or move farther back.
            nearby = abs(active[k] - active[start]) <= 10
            continuous = k > start and active[k-1] - active[start] == k - 1 - start
            if (2 <= gap <= 7 and (nearby or continuous)
                    and active[k + 4] - active[k] == 4
                    and active[k - 1] - active[k - 4] == 3
                    and max(levels[active[k]:active[k] + 3]) >= 4 * threshold):
                choices.append(k)
        if len(choices) != 1:
            continue
        onset = choices[0]
        # If the next boundary was interpolated, allow it to move at most
        # 60 ms so a short word still has 160 ms for a distinct highlight.
        if (end - onset < 8 and i + 2 < len(cuts) and onset + 8 <= cuts[i + 2] - 5
                and active[onset + 8] - active[onset] == 8):
            cuts[i + 1] = onset + 8
        cuts[i] = onset


def align(text: str, levels: list[int], *, language: str = "") -> list[Word]:
    """Allocate syllable weights over audible 20 ms frames, snapping to nearby pauses.

    This is acoustic timing, not word recognition. Keep repeated lines scene-local.
    """
    tokens = norm_text(text).split()
    if not tokens or not levels or max(levels) < 60:
        return []
    threshold = max(50, sorted(levels)[int(len(levels)*0.9)] * .045)
    active = [i for i, level in enumerate(levels) if level > threshold]
    # Ignore isolated codec clicks before or after a sustained utterance.
    if len(active) >= 5:
        if active[2] - active[0] > 5:
            active = active[1:] if active[1]-active[0] > 4 else active[2:]
        if active[-1] - active[-3] > 5:
            active = active[:-1] if active[-1]-active[-2] > 4 else active[:-2]
    is_ro = language.lower().split("-")[0] == "ro"
    if is_ro:
        clean = _ro_pause_activity(active, levels, threshold)
        if len(clean) >= 2 * len(tokens):
            active = clean
    if len(active) < 2 * len(tokens):
        return []
    weights = [2.4 if w.strip(".,;:!?()").isdigit() else .45 + .85 * len(re.findall(r"[aeiouăâîéèêöüäαεηιουω]+", w.casefold()))
               + .11 * len(w.strip(".,;:!?()")) for w in tokens]
    # Anchor strong gaps first. Allocate the remaining words inside each
    # utterance independently, so an early pause cannot shift later phrases.
    prefix = [0.0]
    for weight in weights:
        prefix.append(prefix[-1] + weight)
    anchors = _pause_map(tokens, active, prefix)
    cuts = [0]
    ordered = sorted(anchors)
    for left, right in zip(ordered, ordered[1:]):
        for i in range(left+1, right):
            fraction = (prefix[i] - prefix[left])/(prefix[right]-prefix[left])
            target = anchors[left] + fraction*(anchors[right]-anchors[left])
            lo, hi = cuts[-1] + 2, anchors[right] - 2*(right-i)
            mid = max(lo, min(hi, round(target)))
            radius = min(10, max(3, round(.5 * len(active)/len(tokens))))
            choices = range(max(lo, mid-radius), min(hi, mid+radius)+1)
            cuts.append(min(choices, key=lambda k: abs(k-mid) - .8*min(10, active[k]-active[k-1]-1)))
        cuts.append(anchors[right])
    if is_ro:
        _snap_ro_numbers(tokens, active, cuts, levels, threshold)
        _snap_ro_lip_stops(tokens, active, cuts, levels, threshold)
    return [Word(w, active[a]/50, (active[b-1]+1)/50)
            for w, a, b in zip(tokens, cuts, cuts[1:])]


def narration(path: str, text: str, *, language: str = "") -> tuple[float, list[Word]]:
    """Measure decoded duration rather than padded avatar length or MP3 metadata."""
    proc = subprocess.run([ffmpeg_exe(), "-v", "error", "-nostdin", "-i", path, "-vn",
                           "-t", "601", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"],
                          capture_output=True, timeout=60)
    if proc.returncode or not proc.stdout:
        raise ValueError("Unreadable narration")
    pcm = memoryview(proc.stdout).cast("h")
    levels = [max(map(abs, pcm[i:i+160])) for i in range(0, len(pcm), 160)]
    return len(pcm)/8000, align(text, levels, language=language)
