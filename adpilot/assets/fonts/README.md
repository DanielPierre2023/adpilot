# Bundled fonts

All fonts here are licensed under the SIL Open Font License 1.1 (texts in `licenses/`).
They are used by the creative renderer (`adpilot/render/`) so every supported script
renders with real glyphs on any machine (no OS fonts are used).

| File | Family | Covers | Source |
| --- | --- | --- | --- |
| `Inter-Regular.otf`, `Inter-SemiBold.otf` | Inter | Latin, Greek, Cyrillic | rsms/inter (OFL, `licenses/OFL-Inter.txt`) |
| `Poppins-Bold.ttf` | Poppins | Latin (display) | Indian Type Foundry (OFL, `licenses/OFL-Poppins.txt`) |
| `NotoSans-*.ttf`, `NotoSerif-*.ttf` | Noto Sans / Noto Serif | Latin, Greek, Cyrillic, Vietnamese | Noto Project (`licenses/OFL-Noto.txt`) |
| `NotoSansArabic-*.ttf` | Noto Sans Arabic | Arabic, Persian, Urdu | Noto Project |
| `NotoSansHebrew-*.ttf` | Noto Sans Hebrew | Hebrew | Noto Project |
| `NotoSansDevanagari-*.ttf` | Noto Sans Devanagari | Hindi, Marathi, Nepali | Noto Project |
| `NotoSansThai-*.ttf` | Noto Sans Thai | Thai | Noto Project |
| `NotoSansCJKsc-*-subset.otf` | Noto Sans CJK (SC) | Chinese (GB 2312 + Big5), Japanese (JIS X 0208, kana) | Noto CJK, subset (`licenses/OFL-NotoCJK.txt`) |
| `NotoSansKR-*-hangul.otf` | Noto Sans KR | Korean Hangul | Noto CJK, subset |

The Noto files and the CJK/Hangul subsets are produced by `scripts/build_fonts.py`
(re-run it to update them; it needs `pip install fonttools` and network access).
Operators can add licensed brand fonts at runtime via `ADPILOT_FONTS_DIR`
(`<Family>-Regular.ttf` / `<Family>-Bold.ttf`).

A brand's own Google Fonts family (as declared on its site) is downloaded at runtime
by `adpilot/render/webfonts.py` and cached in `ADPILOT_FONT_CACHE` (default
`<data dir>/fonts`). Google Fonts families are published under the OFL, Apache 2.0 or
Ubuntu Font Licence, all of which allow use in rendered images. Set
`ADPILOT_WEBFONTS=0` to turn downloads off.
