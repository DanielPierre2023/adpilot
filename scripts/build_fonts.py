"""Rebuild the bundled font set in adpilot/assets/fonts/ (developer tool, not runtime).

The creative renderer (adpilot/render/) draws every script it supports with fonts that
ship inside the package, so a Greek, Arabic, Hebrew, Hindi, Thai, Chinese or Japanese
headline never renders as tofu boxes. All fonts are under the SIL Open Font License 1.1
(licence texts in adpilot/assets/fonts/licenses/).

Sources (Noto Project, https://notofonts.github.io):

* Noto Sans / Noto Serif (Latin, Greek, Cyrillic, Vietnamese)
* Noto Sans Arabic, Hebrew, Devanagari, Thai
* Noto Sans SC (CJK) — SUBSET to the characters of GB 2312, Big5 and JIS X 0208 plus
  CJK punctuation, kana and full-width forms (~17k characters instead of ~31k), which
  keeps each weight near 4 MB instead of 8.5 MB.
* Noto Sans KR — SUBSET to Hangul (all 11,172 syllables + compatibility jamo + ASCII),
  ~1.2 MB per weight; Hanja in Korean text falls back to the CJK font above.

Usage (needs network access and ``pip install fonttools``)::

    python scripts/build_fonts.py            # downloads, subsets, writes the fonts
"""
from __future__ import annotations

import io
import sys
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "adpilot" / "assets" / "fonts"
RAW = "https://raw.githubusercontent.com/"
NOTO = RAW + "notofonts/notofonts.github.io/main/fonts/"

PLAIN = {
    "NotoSans-Regular.ttf": NOTO + "NotoSans/hinted/ttf/NotoSans-Regular.ttf",
    "NotoSans-Bold.ttf": NOTO + "NotoSans/hinted/ttf/NotoSans-Bold.ttf",
    "NotoSerif-Regular.ttf": NOTO + "NotoSerif/hinted/ttf/NotoSerif-Regular.ttf",
    "NotoSerif-Bold.ttf": NOTO + "NotoSerif/hinted/ttf/NotoSerif-Bold.ttf",
    "NotoSansArabic-Regular.ttf": NOTO + "NotoSansArabic/hinted/ttf/NotoSansArabic-Regular.ttf",
    "NotoSansArabic-Bold.ttf": NOTO + "NotoSansArabic/hinted/ttf/NotoSansArabic-Bold.ttf",
    "NotoSansHebrew-Regular.ttf": NOTO + "NotoSansHebrew/hinted/ttf/NotoSansHebrew-Regular.ttf",
    "NotoSansHebrew-Bold.ttf": NOTO + "NotoSansHebrew/hinted/ttf/NotoSansHebrew-Bold.ttf",
    "NotoSansDevanagari-Regular.ttf": NOTO + "NotoSansDevanagari/hinted/ttf/NotoSansDevanagari-Regular.ttf",
    "NotoSansDevanagari-Bold.ttf": NOTO + "NotoSansDevanagari/hinted/ttf/NotoSansDevanagari-Bold.ttf",
    "NotoSansThai-Regular.ttf": NOTO + "NotoSansThai/hinted/ttf/NotoSansThai-Regular.ttf",
    "NotoSansThai-Bold.ttf": NOTO + "NotoSansThai/hinted/ttf/NotoSansThai-Bold.ttf",
}
CJK = {
    "NotoSansCJKsc-Regular-subset.otf": RAW + "notofonts/noto-cjk/main/Sans/SubsetOTF/SC/NotoSansSC-Regular.otf",
    "NotoSansCJKsc-Bold-subset.otf": RAW + "notofonts/noto-cjk/main/Sans/SubsetOTF/SC/NotoSansSC-Bold.otf",
}
HANGUL = {
    "NotoSansKR-Regular-hangul.otf": RAW + "notofonts/noto-cjk/main/Sans/SubsetOTF/KR/NotoSansKR-Regular.otf",
    "NotoSansKR-Bold-hangul.otf": RAW + "notofonts/noto-cjk/main/Sans/SubsetOTF/KR/NotoSansKR-Bold.otf",
}
LICENSES = {
    "OFL-Noto.txt": RAW + "google/fonts/main/ofl/notosans/OFL.txt",
    "OFL-NotoCJK.txt": RAW + "notofonts/noto-cjk/main/Sans/LICENSE",
    "OFL-Poppins.txt": RAW + "google/fonts/main/ofl/poppins/OFL.txt",
    "OFL-Inter.txt": RAW + "google/fonts/main/ofl/inter/OFL.txt",
}


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "adpilot-font-build/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:      # noqa: S310 (fixed https URLs)
        return r.read()


def _codec_chars(enc: str) -> set[int]:
    out: set[int] = set()
    for b1 in range(0x81, 0xFF):
        for b2 in range(0x40, 0xFF):
            try:
                out.update(ord(c) for c in bytes([b1, b2]).decode(enc))
            except UnicodeDecodeError:
                pass
    return out


def cjk_charset() -> set[int]:
    chars = _codec_chars("gb2312") | _codec_chars("big5") | _codec_chars("shift_jis")
    chars |= set(range(0x20, 0x7F))                 # ASCII (digits/punctuation inside CJK runs)
    chars |= set(range(0x2000, 0x2070))             # general punctuation
    chars |= set(range(0x3000, 0x3100))             # CJK symbols/punctuation, kana
    chars |= set(range(0x31F0, 0x3200))             # katakana phonetic extensions
    chars |= set(range(0xFF00, 0xFFF0))             # half/full-width forms
    return chars


def hangul_charset() -> set[int]:
    return set(range(0xAC00, 0xD7A4)) | set(range(0x3131, 0x318F)) | set(range(0x1100, 0x1200)) \
        | set(range(0x20, 0x7F))


def _subset(url: str, chars: set[int], out: Path) -> int:
    from fontTools import subset
    from fontTools.ttLib import TTFont

    font = TTFont(io.BytesIO(_get(url)))
    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    opts.notdef_outline = True
    opts.hinting = False
    sub = subset.Subsetter(opts)
    sub.populate(unicodes=chars)
    sub.subset(font)
    font.save(str(out))
    return len(font.getBestCmap())


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "licenses").mkdir(exist_ok=True)
    for name, url in PLAIN.items():
        (OUT / name).write_bytes(_get(url))
        print("wrote", name)
    for table, chars in ((CJK, cjk_charset()), (HANGUL, hangul_charset())):
        for name, url in table.items():
            print("wrote", name, _subset(url, chars, OUT / name), "chars")
    for name, url in LICENSES.items():
        (OUT / "licenses" / name).write_bytes(_get(url))
        print("wrote licenses/" + name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
