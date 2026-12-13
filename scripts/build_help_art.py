#!/usr/bin/env python3
"""Generate the illustrated Help pictures (adpilot/api/static/help/*.svg) in the Machine
design system: blueprint grid, white panels, teal accent, Space Mono labels. Pure
stdlib; run it after changing a picture so the SVGs in the repo stay reproducible.
The one PNG in that folder (fb-1-settings.png) is a real Studio screenshot."""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parents[1] / "adpilot" / "api" / "static" / "help"
W, H = 800, 500
INK, MUTED, LINE, PANEL, BG, GRID = "#13172A", "#5C6473", "#E6E9F0", "#FFFFFF", "#F7F8FB", "#EAEDF3"
ACCENT, ACCENT_SOFT, OK, OK_SOFT, SIDE = "#0E7D9C", "#E2F0F4", "#1F8F5F", "#E3F4EB", "#14182A"
FB, CF, CONVEX = "#1877F2", "#F6821F", "#EE342F"
FD = "Archivo, 'Hanken Grotesk', system-ui, sans-serif"
FB_ = "'Hanken Grotesk', system-ui, sans-serif"
FM = "'Space Mono', ui-monospace, monospace"


def text(x, y, s, *, size=13, fill=INK, weight=400, family=FB_, anchor="start", mono=False, upper=False):
    if mono:
        family, size = FM, size or 10.5
        s = s.upper() if upper else s
    extra = ' letter-spacing=".06em"' if mono else ""
    return (f'<text x="{x}" y="{y}" font-family="{escape(family, {chr(34): "&quot;"})}" font-size="{size}" '
            f'fill="{fill}" font-weight="{weight}" text-anchor="{anchor}"{extra}>{escape(s)}</text>')


def rect(x, y, w, h, *, fill=PANEL, stroke=LINE, r=10, sw=1, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>'


def pill(x, y, s, *, fill=ACCENT_SOFT, color=ACCENT, w=None):
    w = w or int(len(s) * 7.2 + 22)
    return rect(x, y, w, 24, fill=fill, stroke="none", r=12) + text(x + w / 2, y + 16, s, size=12, fill=color, weight=600, anchor="middle")


def button(x, y, w, s, *, fill=ACCENT, color="#fff", ghost=False):
    if ghost:
        return rect(x, y, w, 38, fill="#fff", stroke=LINE, r=10) + text(x + w / 2, y + 24, s, size=13.5, fill=INK, weight=600, anchor="middle")
    return rect(x, y, w, 38, fill=fill, stroke="none", r=10) + text(x + w / 2, y + 24, s, size=13.5, fill=color, weight=700, anchor="middle")


def field(x, y, w, label, value, *, secret=False):
    return (text(x, y - 6, label, size=10.5, mono=True, upper=True, fill=MUTED, weight=700)
            + rect(x, y, w, 36, fill="#fff", stroke=LINE, r=9)
            + text(x + 12, y + 23, "●●●●●●●●●●●●" if secret else value, size=13, fill=INK if value else MUTED))


def check(x, y, on=True):
    if on:
        return (rect(x, y, 18, 18, fill=ACCENT, stroke="none", r=5)
                + f'<path d="M{x+4.5} {y+9.5}l3 3 6-6.5" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>')
    return rect(x, y, 18, 18, fill="#fff", stroke="#B9C0CE", r=5)


def badge(x, y, s, color):
    return rect(x, y, 30, 30, fill=color, stroke="none", r=8) + text(x + 15, y + 20, s, size=13, fill="#fff", weight=800, anchor="middle", family=FD)


def arrow(x1, y1, x2, y2):
    return (f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{ACCENT}" stroke-width="2" fill="none" marker-end="url(#ah)"/>')


def caption(x, y, w, s):
    return rect(x, y, w, 34, fill=SIDE, stroke="none", r=9) + text(x + w / 2, y + 22, s, size=12.5, fill="#fff", weight=600, anchor="middle")


def frame(title, parts, *, bar=ACCENT, bar_text="#fff", x=40, y=46, w=W - 80, h=H - 92):
    grid = "".join(f'<path d="M{i} 0V{H}" stroke="{GRID}"/>' for i in range(0, W, 44)) + \
           "".join(f'<path d="M0 {i}H{W}" stroke="{GRID}"/>' for i in range(0, H, 44))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img">'
            f'<defs><marker id="ah" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto">'
            f'<path d="M0 0L8 4 0 8z" fill="{ACCENT}"/></marker>'
            f'<clipPath id="win"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14"/></clipPath></defs>'
            f'<rect width="{W}" height="{H}" fill="{BG}"/>{grid}'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{PANEL}" stroke="{LINE}"/>'
            f'<g clip-path="url(#win)"><rect x="{x}" y="{y}" width="{w}" height="40" fill="{bar}"/></g>'
            + text(x + 18, y + 25, title, size=14, fill=bar_text, weight=700, family=FD)
            + "".join(parts) + "</svg>")


def fb_login():
    p = [text(90, 136, "Log in to continue to AdPilot", size=18, weight=700, family=FD),
         text(90, 160, "Use the personal profile that manages your Page — not the Page itself.", size=13, fill=MUTED),
         field(90, 198, 400, "Email or phone", "maria@demo-brand.com"),
         field(90, 262, 400, "Password", "", secret=True),
         button(90, 318, 400, "Log in", fill=FB),
         rect(540, 120, 190, 150, fill=BG, stroke=LINE, r=12, dash="4 4"),
         text(635, 150, "Your Page", size=10.5, mono=True, upper=True, fill=MUTED, weight=700, anchor="middle"),
         badge(620, 168, "D", ACCENT), text(635, 222, "Demo brand", size=13, weight=600, anchor="middle"),
         text(635, 242, "Admin: Maria", size=12, fill=MUTED, anchor="middle"),
         caption(90, 388, 400, "AdPilot never sees your password")]
    return frame("facebook.com — Log in", p, bar=FB)


def fb_choose():
    rows = [("Pages", [("Demo brand", True), ("Demo brand — Outlet", False)]),
            ("Instagram accounts", [("@demobrand (Business)", True)])]
    p = [text(90, 130, "What AdPilot can access", size=18, weight=700, family=FD),
         text(90, 152, "Tick the Page and the Instagram account it may post to, then keep every permission on.", size=12.5, fill=MUTED)]
    y = 180
    for head, items in rows:
        p.append(text(90, y, head, size=10.5, mono=True, upper=True, fill=MUTED, weight=700)); y += 12
        for name, on in items:
            p += [rect(90, y, 330, 36, fill="#fff", stroke=LINE, r=9), check(102, y + 9, on), text(130, y + 23, name, size=13)]
            y += 42
        y += 10
    perms = ["Manage and publish posts", "Read Page engagement", "Publish to Instagram", "See the Pages you manage"]
    p.append(text(460, 180, "Permissions", size=10.5, mono=True, upper=True, fill=MUTED, weight=700))
    for i, s in enumerate(perms):
        p += [check(460, 196 + i * 30, True), text(488, 210 + i * 30, s, size=13)]
    p += [button(460, 330, 120, "Cancel", ghost=True), button(600, 330, 130, "Done", fill=FB),
          caption(90, 400, 640, "Untick nothing: a missing permission means AdPilot cannot publish later")]
    return frame("facebook.com — AdPilot would like to", p, bar=FB)


def fb_connected():
    p = [text(90, 128, "Social accounts", size=20, weight=800, family=FD),
         rect(90, 150, 620, 150, fill="#fff", stroke=LINE, r=12),
         text(110, 184, "Facebook & Instagram", size=15, weight=600),
         pill(470, 166, "✓ Facebook", fill=OK_SOFT, color=OK, w=108), pill(588, 166, "✓ Instagram", fill=OK_SOFT, color=OK, w=110),
         text(110, 212, "Posting as Demo brand · @demobrand", size=13, fill=MUTED),
         button(110, 240, 210, "Connect with Facebook"), button(332, 240, 120, "Disconnect", ghost=True),
         rect(250, 330, 300, 44, fill=SIDE, stroke="none", r=11),
         f'<circle cx="276" cy="352" r="8" fill="{OK}"/>', text(300, 357, "Facebook connected", size=13.5, fill="#fff", weight=600),
         caption(90, 400, 620, "Both ticks green: the Page and its Instagram account are ready to publish")]
    return frame("AdPilot — Settings", p)


def ig_link():
    p = [rect(70, 120, 200, 190, fill="#fff", stroke=LINE, r=14),
         '<circle cx="170" cy="170" r="30" fill="url(#ig)"/>',
         text(170, 222, "@demobrand", size=14, weight=700, anchor="middle"),
         pill(118, 236, "Business account", w=104), text(170, 290, "Instagram", size=10.5, mono=True, upper=True, fill=MUTED, weight=700, anchor="middle"),
         rect(300, 120, 200, 190, fill="#fff", stroke=LINE, r=14),
         badge(385, 140, "D", FB), text(400, 222, "Demo brand", size=14, weight=700, anchor="middle"),
         pill(352, 236, "Facebook Page", w=96), text(400, 290, "Facebook", size=10.5, mono=True, upper=True, fill=MUTED, weight=700, anchor="middle"),
         rect(530, 120, 200, 190, fill=SIDE, stroke="none", r=14),
         text(630, 200, "AdPilot", size=20, weight=800, fill="#fff", family=FD, anchor="middle"),
         text(630, 226, "publishes to both", size=12.5, fill="#C7CBD6", anchor="middle"),
         arrow(272, 215, 298, 215), arrow(298, 215, 272, 215), arrow(502, 215, 528, 215),
         text(285, 198, "linked", size=10.5, mono=True, fill=ACCENT, weight=700, anchor="middle"),
         text(70, 350, "Instagram app → Settings → Account type and tools → Switch to professional account", size=13),
         text(70, 374, "Facebook → your Page → Settings → Linked accounts → Instagram → Connect", size=13),
         caption(70, 400, 660, "Only a professional Instagram account linked to the Page can be published to")]
    defs = '<linearGradient id="ig" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F58529"/><stop offset=".5" stop-color="#DD2A7B"/><stop offset="1" stop-color="#8134AF"/></linearGradient>'
    svg = frame("Before Instagram shows up", p)
    return svg.replace("<defs>", "<defs>" + defs, 1)


def cloudflare():
    rows = [("META_APP_ID", "Secret"), ("META_APP_SECRET", "Secret"), ("ADPILOT_META_AD_LIBRARY_TOKEN", "Secret"),
            ("WAVESPEED_API_KEY", "Secret"), ("ADPILOT_PUBLIC_ORIGIN", "Text")]
    p = [text(70, 118, "Workers & Pages  ›  adpilot  ›  Settings", size=12, fill=MUTED),
         text(70, 148, "Variables and Secrets", size=18, weight=700, family=FD),
         button(600, 122, 130, "+ Add", fill=CF)]
    for i, (name, kind) in enumerate(rows):
        y = 176 + i * 36
        p += [f'<path d="M70 {y+30}H730" stroke="{LINE}"/>', text(80, y + 20, name, size=12.5, mono=True, weight=700),
              pill(440, y + 2, kind, fill=ACCENT_SOFT if kind == "Secret" else BG, color=ACCENT if kind == "Secret" else MUTED, w=64),
              text(530, y + 20, "••••••••••••" if kind == "Secret" else "https://adpilot.example", size=12.5, fill=MUTED)]
    p += [rect(70, 372, 400, 60, fill=BG, stroke=LINE, r=10, dash="4 4"),
          text(86, 396, "Type", size=10.5, mono=True, upper=True, fill=MUTED, weight=700),
          rect(86, 402, 120, 24, fill="#fff", stroke=ACCENT, r=6), text(146, 418, "Secret ▾", size=12, weight=600, anchor="middle"),
          text(220, 418, "← always Secret for keys and tokens", size=12.5, fill=MUTED),
          button(600, 384, 130, "Deploy", fill=CF),
          text(400, 446, "After every added or changed secret press Deploy: the container restarts with it", size=12.5, fill=MUTED, anchor="middle")]
    return frame("Cloudflare dashboard", p, bar=CF)


def meta_app():
    p = [text(70, 118, "My Apps  ›  AdPilot  ›  Facebook Login for Business  ›  Settings", size=12, fill=MUTED),
         text(70, 148, "Client OAuth settings", size=18, weight=700, family=FD),
         field(70, 188, 660, "Valid OAuth Redirect URIs", "https://your-host/connect/meta/callback  +  …/connections/facebook/callback"),
         text(70, 250, "App settings › Basic", size=10.5, mono=True, upper=True, fill=MUTED, weight=700),
         field(70, 280, 300, "App ID", "1234567890123456"), field(430, 280, 300, "App secret", "", secret=True),
         text(70, 350, "App domains: your-host          Privacy policy URL: https://your-host/privacy", size=12.5, fill=MUTED),
         arrow(730, 300, 700, 300),
         caption(70, 392, 660, "App ID → Cloudflare secret META_APP_ID · App secret → META_APP_SECRET")]
    return frame("developers.facebook.com", p, bar="#0A2A52")


def ad_library():
    p = [text(70, 120, "Graph API Explorer", size=18, weight=700, family=FD),
         rect(70, 140, 300, 190, fill="#fff", stroke=LINE, r=12),
         text(86, 166, "Meta App", size=10.5, mono=True, upper=True, fill=MUTED, weight=700),
         rect(86, 174, 268, 30, fill=BG, stroke=LINE, r=7), text(98, 194, "AdPilot ▾", size=12.5),
         text(86, 228, "User or Page", size=10.5, mono=True, upper=True, fill=MUTED, weight=700),
         rect(86, 236, 268, 30, fill=BG, stroke=LINE, r=7), text(98, 256, "User Token ▾", size=12.5),
         button(86, 282, 268, "Generate Access Token", fill=FB),
         arrow(372, 235, 410, 235),
         rect(414, 140, 316, 190, fill="#fff", stroke=LINE, r=12),
         text(430, 166, "Access Token Debugger", size=14, weight=700, family=FD),
         text(430, 190, "Expires: in about 1 hour", size=12.5, fill=MUTED),
         text(430, 212, "Type: User · App: AdPilot", size=12.5, fill=MUTED),
         button(430, 236, 284, "Extend Access Token", ghost=True),
         text(430, 300, "→ Expires: in about 60 days", size=12.5, fill=OK, weight=600),
         arrow(572, 332, 572, 362),
         rect(70, 366, 660, 54, fill=SIDE, stroke="none", r=12),
         text(90, 388, "Cloudflare · Variables and Secrets · type Secret", size=10.5, mono=True, upper=True, fill="#8A91A4", weight=700),
         text(90, 408, "ADPILOT_META_AD_LIBRARY_TOKEN = EAAB…  then Deploy", size=13, fill="#fff", weight=600, family=FM),
         text(400, 444, "First: confirm your identity at facebook.com/ID (needed for the Ad Library API; takes a few days)", size=12.5, fill=MUTED, anchor="middle")]
    return frame("developers.facebook.com/tools/explorer", p, bar="#0A2A52")


def convex():
    p = [text(70, 118, "adpilot  ›  Production  ›  Settings", size=12, fill=MUTED),
         text(70, 148, "Environment Variables", size=18, weight=700, family=FD),
         f'<path d="M70 196H730" stroke="{LINE}"/>',
         text(80, 186, "ADPILOT_BACKEND_KEY", size=12.5, mono=True, weight=700), text(440, 186, "••••••••••••••••••••••••", size=12.5, fill=MUTED),
         rect(70, 220, 660, 110, fill=BG, stroke=LINE, r=12, dash="4 4"),
         text(90, 248, "The same value in two places", size=10.5, mono=True, upper=True, fill=MUTED, weight=700),
         text(90, 274, "1. Convex → Settings → Environment Variables → ADPILOT_BACKEND_KEY", size=13),
         text(90, 298, "2. Cloudflare → adpilot Worker → Variables and Secrets → ADPILOT_BACKEND_KEY (Secret) → Deploy", size=13),
         text(90, 320, "Until both match, every store call answers 503 \"server misconfigured\".", size=12.5, fill=MUTED),
         button(600, 356, 130, "Save", fill=CONVEX),
         caption(70, 410, 660, "Nothing else goes to Convex: provider keys and app secrets live only in Cloudflare")]
    return frame("Convex dashboard", p, bar=CONVEX)


PICTURES = {
    "fb-2-login.svg": fb_login, "fb-3-choose.svg": fb_choose, "fb-4-connected.svg": fb_connected,
    "ig-link.svg": ig_link, "op-cloudflare.svg": cloudflare, "op-meta-app.svg": meta_app,
    "op-adlib.svg": ad_library, "op-convex.svg": convex,
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in PICTURES.items():
        (OUT / name).write_text(fn(), encoding="utf-8")
        print("wrote", OUT / name)


if __name__ == "__main__":
    main()
