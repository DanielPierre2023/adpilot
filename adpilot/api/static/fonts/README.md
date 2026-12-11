# Self-hosted fonts

The Machine design system typefaces, served from `/static/fonts/` so no page loads
fonts from a third party (no visitor IP is sent to Google Fonts; the CSP allows
`font-src 'self'` only).

| Family | Use | Files | Licence |
| --- | --- | --- | --- |
| Archivo (variable, wght 100–900) | display / headings | `archivo-latin*-wght-normal.woff2` | SIL OFL 1.1, `licenses/OFL-Archivo.txt` |
| Hanken Grotesk (variable, wght 100–900) | body | `hanken-grotesk-latin*-wght-normal.woff2` | SIL OFL 1.1, `licenses/OFL-HankenGrotesk.txt` |
| Space Mono 400 / 700 | labels | `space-mono-latin*-{400,700}-normal.woff2` | SIL OFL 1.1, `licenses/OFL-SpaceMono.txt` |

Source: the Fontsource npm packages `@fontsource-variable/archivo`,
`@fontsource-variable/hanken-grotesk` and `@fontsource/space-mono`, version 5.3.1,
Latin and Latin Extended subsets (English, Romanian, French, German). Greek text uses
the system UI font. `fonts.css` declares the faces with `unicode-range`, so a browser
downloads only the subsets a page uses. Pages link it with
`<link rel="stylesheet" href="/static/fonts/fonts.css">`.

## Editor preview fonts

The creative editor previews text in the renderer's own font files (Inter Regular /
SemiBold and Poppins Bold from `adpilot/assets/fonts/`, SIL OFL 1.1, `licenses/OFL-Inter.txt`
and `licenses/OFL-Poppins.txt`), served by
`GET /studio/fonts/{name}` (whitelisted names only, signed-in users). The studio
declares them as `AdPilot Inter` / `AdPilot Poppins`, so what the editor shows is
what the exported PNG draws.
