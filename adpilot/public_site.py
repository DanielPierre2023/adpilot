"""The public site: URL scheme, language selection, SEO head tags and the shared footer.

Every public HTML page (``/``, ``/docs``, ``/help`` and the legal pages) is served
through :func:`respond`, which

* picks the language: ``?lang=en|ro|el|fr|de`` when given (crawlable, distinct URLs),
  otherwise the best match of ``Accept-Language``, otherwise English;
* sets ``<html lang>`` to the language the page BODY is written in, which is the chosen
  language when the page is available in it (:data:`PAGES`) and English otherwise. The
  shared chrome (footer) is always in the chosen language and carries its own
  ``lang`` attribute when it differs from the body;
* adds a ``<link rel="canonical">`` and ``hreflang`` alternates for every language the
  page is available in, plus ``x-default`` (the bare path, whose language is
  negotiated). The canonical is the URL itself (``/p?lang=xx``, or the bare ``/p``);
  a ``?lang=xx`` whose body is not written in ``xx`` yet is canonical to the English
  URL ``/p?lang=en``. Absolute URLs use ``ADPILOT_PUBLIC_ORIGIN``; without it the
  links are root-relative (the Host header is never trusted);
* puts the shared footer (:func:`footer`) in place of ``<!--SITE_FOOTER-->`` or, when a
  page has no marker, right before ``</body>``;
* answers through :func:`adpilot.csp.page_response` (per-response script nonce) with
  ``Content-Language`` and ``Vary: Accept-Language``.

Legal URL scheme (one path per page, language as a query parameter):
``/legal`` legal notice (imprint), ``/terms``, ``/privacy``, ``/cookies``,
``/accessibility``, ``/withdraw`` (Consumer Rights Directive Art. 11a withdrawal
function) and ``/report`` (Digital Services Act Art. 16 notice of illegal content).
Pages without their own HTML yet are rendered by :func:`stub_page`.

All text that reaches HTML is escaped here; the company facts come from
:mod:`adpilot.company`.
"""
from __future__ import annotations

import datetime as _dt
import re
from html import escape
from typing import Optional
from urllib.parse import quote

from . import company

LOCALES: tuple[str, ...] = company.LOCALES
DEFAULT_LANG = "en"
FOOTER_MARKER = "<!--SITE_FOOTER-->"
STYLESHEET = "/static/public-site.css"
LANG_NAMES = {"en": "English", "ro": "Română", "el": "Ελληνικά", "fr": "Français", "de": "Deutsch"}
_ALL = LOCALES
_EN = ("en",)

# path -> the languages the page body exists in. A page lists a language here only once
# its content is written in it; until then that language gets the English body with a
# localized footer, and no hreflang alternate for it.
PAGES: dict[str, tuple[str, ...]] = {
    "/": _ALL, "/docs": _ALL, "/help": _ALL,
    "/legal": _ALL, "/terms": _ALL, "/privacy": _ALL, "/cookies": _ALL,
    "/accessibility": _ALL, "/withdraw": _ALL, "/report": _ALL,
}
LEGAL_PATHS: tuple[str, ...] = ("/legal", "/terms", "/privacy", "/cookies", "/accessibility",
                                "/withdraw", "/report")
# pages that are still placeholders (stub_page): kept out of search indexes until filled
STUB_PATHS: frozenset[str] = frozenset()

TITLES = {
    "/legal": {"en": "Legal notice", "ro": "Informații legale", "el": "Νομικές πληροφορίες",
               "fr": "Mentions légales", "de": "Impressum"},
    "/terms": {"en": "Terms of service", "ro": "Termeni și condiții", "el": "Όροι χρήσης",
               "fr": "Conditions générales", "de": "Allgemeine Geschäftsbedingungen"},
    "/privacy": {"en": "Privacy policy", "ro": "Politica de confidențialitate", "el": "Πολιτική απορρήτου",
                 "fr": "Politique de confidentialité", "de": "Datenschutzerklärung"},
    "/cookies": {"en": "Cookies and local storage", "ro": "Cookie-uri și stocare locală",
                 "el": "Cookies και τοπική αποθήκευση", "fr": "Cookies et stockage local",
                 "de": "Cookies und lokaler Speicher"},
    "/accessibility": {"en": "Accessibility statement", "ro": "Declarație de accesibilitate",
                       "el": "Δήλωση προσβασιμότητας", "fr": "Déclaration d'accessibilité",
                       "de": "Erklärung zur Barrierefreiheit"},
    "/withdraw": {"en": "Withdraw from a contract", "ro": "Retragerea din contract",
                  "el": "Υπαναχώρηση από τη σύμβαση", "fr": "Rétractation du contrat", "de": "Vertrag widerrufen"},
    "/report": {"en": "Report illegal content", "ro": "Raportați conținut ilegal",
                "el": "Αναφορά παράνομου περιεχομένου", "fr": "Signaler un contenu illicite",
                "de": "Rechtswidrige Inhalte melden"},
}

T = {
    "en": {"company": "Company", "legal": "Legal", "product": "Product", "language": "Language",
           "home": "Home", "docs": "Documentation", "help": "Help center", "studio": "Studio",
           "terms": "Terms", "privacy": "Privacy", "legal_notice": "Legal notice", "cookies": "Cookies",
           "accessibility": "Accessibility", "report": "Report illegal content",
           "pending": "This page is being prepared.",
           "contact": "Questions: write to {email}.",
           "withdraw_now": ("Until the online form is available, you can withdraw by email to {email}. "
                            "Give your name, the contract (the email of your account and your plan) and the "
                            "email address for the confirmation. Sending it before the withdrawal period ends "
                            "is enough."),
           "report_now": ("Until the online form is available, send notices of illegal content to {email} with "
                          "the exact URL, why you consider the content illegal, your name and email address, "
                          "and a statement that the notice is accurate and complete to the best of your "
                          "knowledge."),
           "skip": "Skip to content"},
    "ro": {"company": "Companie", "legal": "Juridic", "product": "Produs", "language": "Limbă",
           "home": "Acasă", "docs": "Documentație", "help": "Centru de ajutor", "studio": "Studio",
           "terms": "Termeni și condiții", "privacy": "Confidențialitate", "legal_notice": "Informații legale",
           "cookies": "Cookie-uri", "accessibility": "Accesibilitate", "report": "Raportați conținut ilegal",
           "pending": "Această pagină este în pregătire.",
           "contact": "Întrebări: scrieți-ne la {email}.",
           "withdraw_now": ("Până când formularul online este disponibil, vă puteți retrage prin e-mail la "
                            "{email}. Indicați numele, contractul (adresa de e-mail a contului și planul) și "
                            "adresa de e-mail pentru confirmare. Este suficient să trimiteți mesajul înainte "
                            "de expirarea perioadei de retragere."),
           "report_now": ("Până când formularul online este disponibil, trimiteți notificările privind "
                          "conținutul ilegal la {email}, cu adresa URL exactă, motivele pentru care considerați "
                          "conținutul ilegal, numele și adresa de e-mail, precum și o declarație că "
                          "notificarea este corectă și completă, după cunoștințele dumneavoastră."),
           "skip": "Salt la conținut"},
    "el": {"company": "Εταιρεία", "legal": "Νομικά", "product": "Προϊόν", "language": "Γλώσσα",
           "home": "Αρχική", "docs": "Τεκμηρίωση", "help": "Κέντρο βοήθειας", "studio": "Studio",
           "terms": "Όροι χρήσης", "privacy": "Απόρρητο", "legal_notice": "Νομικές πληροφορίες",
           "cookies": "Cookies", "accessibility": "Προσβασιμότητα", "report": "Αναφορά παράνομου περιεχομένου",
           "pending": "Η σελίδα αυτή βρίσκεται υπό προετοιμασία.",
           "contact": "Για ερωτήσεις, γράψτε μας στο {email}.",
           "withdraw_now": ("Μέχρι να είναι διαθέσιμη η ηλεκτρονική φόρμα, μπορείτε να υπαναχωρήσετε με email "
                            "στο {email}. Αναφέρετε το ονοματεπώνυμό σας, τη σύμβαση (το email του λογαριασμού "
                            "σας και το πρόγραμμα) και τη διεύθυνση email για την επιβεβαίωση. Αρκεί να το "
                            "στείλετε πριν λήξει η προθεσμία υπαναχώρησης."),
           "report_now": ("Μέχρι να είναι διαθέσιμη η ηλεκτρονική φόρμα, στείλτε τις αναφορές παράνομου "
                          "περιεχομένου στο {email}, με την ακριβή διεύθυνση URL, τους λόγους για τους οποίους "
                          "θεωρείτε το περιεχόμενο παράνομο, το ονοματεπώνυμο και το email σας, καθώς και "
                          "δήλωση ότι η αναφορά είναι ακριβής και πλήρης εξ όσων γνωρίζετε."),
           "skip": "Μετάβαση στο περιεχόμενο"},
    "fr": {"company": "Société", "legal": "Juridique", "product": "Produit", "language": "Langue",
           "home": "Accueil", "docs": "Documentation", "help": "Centre d'aide", "studio": "Studio",
           "terms": "Conditions générales", "privacy": "Confidentialité", "legal_notice": "Mentions légales",
           "cookies": "Cookies", "accessibility": "Accessibilité", "report": "Signaler un contenu illicite",
           "pending": "Cette page est en cours de préparation.",
           "contact": "Questions : écrivez-nous à {email}.",
           "withdraw_now": ("En attendant le formulaire en ligne, vous pouvez vous rétracter par e-mail à "
                            "{email}. Indiquez votre nom, le contrat (l'adresse e-mail de votre compte et votre "
                            "offre) et l'adresse e-mail pour la confirmation. Il suffit de l'envoyer avant la "
                            "fin du délai de rétractation."),
           "report_now": ("En attendant le formulaire en ligne, envoyez vos signalements de contenu illicite à "
                          "{email} avec l'URL exacte, les raisons pour lesquelles vous estimez le contenu "
                          "illicite, vos nom et adresse e-mail, et une déclaration confirmant que le "
                          "signalement est exact et complet à votre connaissance."),
           "skip": "Aller au contenu"},
    "de": {"company": "Unternehmen", "legal": "Rechtliches", "product": "Produkt", "language": "Sprache",
           "home": "Startseite", "docs": "Dokumentation", "help": "Hilfe-Center", "studio": "Studio",
           "terms": "AGB", "privacy": "Datenschutz", "legal_notice": "Impressum", "cookies": "Cookies",
           "accessibility": "Barrierefreiheit", "report": "Rechtswidrige Inhalte melden",
           "pending": "Diese Seite wird gerade vorbereitet.",
           "contact": "Fragen richten Sie bitte an {email}.",
           "withdraw_now": ("Bis das Online-Formular verfügbar ist, können Sie per E-Mail an {email} widerrufen. "
                            "Geben Sie Ihren Namen, den Vertrag (die E-Mail-Adresse Ihres Kontos und Ihren "
                            "Tarif) und die E-Mail-Adresse für die Bestätigung an. Es genügt, die Nachricht vor "
                            "Ablauf der Widerrufsfrist abzusenden."),
           "report_now": ("Bis das Online-Formular verfügbar ist, senden Sie Meldungen rechtswidriger Inhalte "
                          "an {email}: mit der genauen URL, der Begründung, warum Sie den Inhalt für "
                          "rechtswidrig halten, Ihrem Namen und Ihrer E-Mail-Adresse sowie der Erklärung, "
                          "dass die Meldung nach Ihrem besten Wissen richtig und vollständig ist."),
           "skip": "Zum Inhalt springen"},
}

_LANG_TAG = re.compile(r"^([a-zA-Z]{1,8})(?:-[a-zA-Z0-9]{1,8})*$")


# --------------------------------------------------------------------------- #
# language selection
# --------------------------------------------------------------------------- #
def parse_accept_language(header: Optional[str]) -> Optional[str]:
    """The best supported locale in an ``Accept-Language`` header, or None."""
    if not header or len(header) > 512:
        return None
    best: tuple[float, int, str] | None = None
    for i, part in enumerate(header.split(",")[:32]):
        bits = part.strip().split(";")
        tag = bits[0].strip()
        q = 1.0
        for b in bits[1:]:
            b = b.strip()
            if b[:2].lower() == "q=":
                try:
                    q = float(b[2:])
                except ValueError:
                    q = 0.0
        m = _LANG_TAG.match(tag)
        if not m or q <= 0:
            continue
        primary = m.group(1).lower()
        if primary not in LOCALES:
            continue
        cand = (q, -i, primary)
        if best is None or cand > best:
            best = cand
    return best[2] if best else None


def pick_lang(request) -> tuple[str, bool]:
    """``(lang, explicit)``: the ``?lang=`` value when valid (explicit), else the
    ``Accept-Language`` match, else English."""
    q = (request.query_params.get("lang") or "").strip().lower()
    if q in LOCALES:
        return q, True
    return parse_accept_language(request.headers.get("accept-language")) or DEFAULT_LANG, False


def content_lang(path: str, lang: str) -> str:
    """The language the page body is served in for a visitor who chose ``lang``."""
    return lang if lang in PAGES.get(path, _EN) else DEFAULT_LANG


# --------------------------------------------------------------------------- #
# URLs and head tags
# --------------------------------------------------------------------------- #
def page_url(path: str, lang: Optional[str] = None) -> str:
    """The root-relative URL of ``path`` in ``lang`` (``None`` = negotiated, x-default)."""
    return path if not lang else f"{path}?lang={quote(lang)}"


def absolute(url: str) -> str:
    from .media_urls import public_origin

    origin = public_origin()
    return (origin + url) if origin else url


def head_tags(path: str, lang: str, explicit: bool) -> str:
    """Canonical + hreflang alternates for ``path``. ``lang`` is the content language."""
    available = PAGES.get(path, _EN)
    canonical = page_url(path, lang) if (explicit and lang in available) else page_url(path)
    out = [f'<link rel="canonical" href="{escape(absolute(canonical))}">']
    for code in available:
        out.append(f'<link rel="alternate" hreflang="{code}" href="{escape(absolute(page_url(path, code)))}">')
    out.append(f'<link rel="alternate" hreflang="x-default" href="{escape(absolute(page_url(path)))}">')
    out.append(f'<link rel="stylesheet" href="{STYLESHEET}">')
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# footer
# --------------------------------------------------------------------------- #
def _t(lang: str, key: str) -> str:
    return T.get(lang, T["en"]).get(key) or T["en"][key]


def _link(path: str, lang: str, label: str, cls: str = "", current: str = "") -> str:
    c = f' class="{cls}"' if cls else ""
    cur = ' aria-current="page"' if current == path else ""
    return f'<a{c} href="{escape(page_url(path, lang))}"{cur}>{escape(label)}</a>'


# a page written in fewer languages sends the switcher to its localized counterpart
LANG_FALLBACK = {"/docs": "/help"}


def _lang_link(path: str, code: str, *, current: bool) -> str:
    """One language-switcher link. ``hreflang`` is set only when the target really is in
    that language: for a page that does not exist in ``code`` the link goes to its
    localized counterpart (``/docs`` -> ``/help``), else to the page without the hint.
    ``lang`` stays: it is the language of the link text itself."""
    target, hint = path, True
    if code not in PAGES.get(path, _ALL):
        target = LANG_FALLBACK.get(path, path)
        hint = code in PAGES.get(target, _ALL) and target != path
    attrs = f' hreflang="{code}"' if hint else ""
    return (f'<a href="{escape(page_url(target, code))}"{attrs} lang="{code}"'
            + (' aria-current="true"' if current else "") + f">{escape(LANG_NAMES[code])}</a>")


def footer(path: str, lang: str, body_lang: Optional[str] = None) -> str:
    """The shared footer for ``path`` in ``lang``: company block, product and legal links,
    the withdrawal function link and the language switcher. Every value is escaped."""
    lang = lang if lang in LOCALES else DEFAULT_LANG
    lang_attr = f' lang="{lang}"' if body_lang and body_lang != lang else ""
    lines = company.legal_notice_lines(lang)
    rows = []
    for label, value in lines:
        if not label:
            rows.append(f"<li>{escape(value)}</li>")
        elif value == company.EMAIL:
            rows.append(f'<li><span class="ps-k">{escape(label)}:</span> '
                        f'<a href="mailto:{escape(value)}">{escape(value)}</a></li>')
        else:
            rows.append(f'<li><span class="ps-k">{escape(label)}:</span> {escape(value)}</li>')
    product = "".join(_link(p, lang, _t(lang, k), current=path)
                      for p, k in (("/", "home"), ("/docs", "docs"), ("/help", "help")))
    product += f'<a href="/app">{escape(_t(lang, "studio"))}</a>'
    legal = "".join(_link(p, lang, _t(lang, k), current=path) for p, k in (
        ("/terms", "terms"), ("/privacy", "privacy"), ("/legal", "legal_notice"), ("/cookies", "cookies"),
        ("/accessibility", "accessibility"), ("/report", "report")))
    langs = "".join(_lang_link(path, code, current=code == lang) for code in LOCALES)
    withdraw = _link("/withdraw", lang, company.WITHDRAW_LABEL[lang], cls="ps-withdraw", current=path)
    year = _dt.date.today().year
    return (
        f'<footer class="ps-foot" id="site-footer"{lang_attr}><div class="ps-in">'
        f'<div class="ps-co"><div class="ps-h">{escape(_t(lang, "company"))}</div>'
        f'<ul class="ps-facts">{"".join(rows)}</ul></div>'
        f'<nav class="ps-col" aria-label="{escape(_t(lang, "product"))}"><div class="ps-h">'
        f'{escape(_t(lang, "product"))}</div>{product}</nav>'
        f'<nav class="ps-col" aria-label="{escape(_t(lang, "legal"))}"><div class="ps-h">'
        f'{escape(_t(lang, "legal"))}</div>{legal}</nav>'
        f'<div class="ps-col"><div class="ps-h" id="ps-lang-h">{escape(_t(lang, "language"))}</div>'
        f'<nav class="ps-langs" aria-labelledby="ps-lang-h">{langs}</nav></div>'
        f'</div><div class="ps-bar">{withdraw}'
        f'<span class="ps-copy">© {year} {escape(company.NAME)}</span></div></footer>'
    )


# --------------------------------------------------------------------------- #
# page assembly
# --------------------------------------------------------------------------- #
_HTML_TAG = re.compile(r"<html\b[^>]*>", re.IGNORECASE)


def decorate(html: str, path: str, lang: str, explicit: bool) -> str:
    """Set ``<html lang>``, add the head tags and the shared footer to a page."""
    body_lang = content_lang(path, lang)
    html = _HTML_TAG.sub(f'<html lang="{body_lang}">', html, count=1)
    tags = head_tags(path, body_lang, explicit)
    i = html.lower().find("</head>")
    if i >= 0:
        html = html[:i] + tags + "\n" + html[i:]
    foot = footer(path, lang, body_lang)
    if FOOTER_MARKER in html:
        return html.replace(FOOTER_MARKER, foot, 1)
    j = html.lower().rfind("</body>")
    return (html[:j] + foot + "\n" + html[j:]) if j >= 0 else html + foot


def respond(request, path: str, html: str):
    """The page response for public ``path`` built from ``html`` (see module docstring)."""
    from . import csp

    lang, explicit = pick_lang(request)
    resp = csp.page_response(decorate(html, path, lang, explicit), path.strip("/") or "landing")
    resp.headers["Content-Language"] = content_lang(path, lang)
    resp.headers["Vary"] = "Accept-Language"
    return resp


def _stub_body(path: str, lang: str) -> str:
    email = company.EMAIL
    mail = f'<a href="mailto:{escape(email)}">{escape(email)}</a>'
    if path == "/legal":
        lines = company.legal_notice_lines(lang)
        head = "".join(f"<p><strong>{escape(v)}</strong></p>" if i == 0 else f"<p>{escape(v)}</p>"
                       for i, (k, v) in enumerate(lines) if not k)
        rows = "".join(f"<dt>{escape(k)}</dt>" + (f"<dd>{mail}</dd>" if v == email else f"<dd>{escape(v)}</dd>")
                       for k, v in lines if k)
        return f'{head}<dl class="ps-notice">{rows}</dl>'
    parts = [f"<p>{escape(_t(lang, 'pending'))}</p>"]
    key = {"/withdraw": "withdraw_now", "/report": "report_now"}.get(path)
    text = _t(lang, key) if key else _t(lang, "contact")
    pre, _, post = text.partition("{email}")
    parts.append(f"<p>{escape(pre)}{mail}{escape(post)}</p>")
    return "".join(parts)


def shell(path: str, lang: str, inner: str, *, noindex: bool = False, title: Optional[str] = None) -> str:
    """A public page in the Machine design system around ``inner`` (HTML the caller has
    already escaped): skip link, dark top bar, the main card with the page title, and the
    footer marker. ``respond`` adds the head tags and footer."""
    lang = lang if lang in LOCALES else DEFAULT_LANG
    title = title or TITLES.get(path, {}).get(lang) or TITLES.get(path, {}).get("en") or "AdPilot"
    robots = '<meta name="robots" content="noindex,follow">' if (noindex or path in STUB_PATHS) else ""
    return (
        "<!doctype html>\n"
        f'<html lang="{lang}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>AdPilot — {escape(title)}</title>{robots}"
        '<link rel="stylesheet" href="/static/fonts/fonts.css">'
        "</head><body class=\"ps-page\">"
        f'<a class="ps-skip" href="#main">{escape(_t(lang, "skip"))}</a>'
        f'<header class="ps-top"><a class="ps-brand" href="{escape(page_url("/", lang))}">AdPilot</a></header>'
        f'<main id="main" class="ps-main"><div class="ps-kick">{escape(_t(lang, "legal"))}</div>'
        f"<h1>{escape(title)}</h1>{inner}</main>"
        f"{FOOTER_MARKER}</body></html>"
    )


def stub_page(path: str, lang: str) -> str:
    """A minimal page for a public path that has no HTML of its own yet (``/legal``
    already lists the company facts)."""
    lang = lang if lang in LOCALES else DEFAULT_LANG
    return shell(path, lang, _stub_body(path, lang))


def stub_response(request, path: str):
    lang, _ = pick_lang(request)
    return respond(request, path, stub_page(path, content_lang(path, lang)))
