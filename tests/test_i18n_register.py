"""Every UI string uses one form of address per language.

Greek, French and German address the user formally (εσείς / vous / Sie);
Romanian keeps the informal "tu" that the whole Romanian table already uses.
The scan covers the studio's own table and every extension's AP.i18n.add table.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

_DUMP = r"""
const fs = require('fs'), path = require('path');
const root = process.argv[process.argv.length - 1];
const html = fs.readFileSync(path.join(root, 'adpilot/api/studio.html'), 'utf8');
const js = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi)].map(m => m[1]).join('\n');
const a = js.indexOf('const I18N={'), b = js.indexOf('\n};\n', a) + 3;
const I18N = (new Function('return (' + js.slice(a + 11, b - 1) + ')'))();
const out = {};
for (const L of Object.keys(I18N)) { out[L] = {}; for (const k in I18N[L]) out[L][k] = {v: I18N[L][k], src: 'studio.html'}; }
const {makeDom} = require(path.join(root, 'tests/studio_fake_dom.js'));
const document = makeDom(); document.getElementById = () => null;
let cur = '';
const i18n = {add: (L, d) => { out[L] = out[L] || {}; for (const k in d) out[L][k] = {v: d[k], src: cur}; },
              locale: () => 'en', languages: () => ['en', 'ro', 'el', 'fr', 'de']};
const noop = new Proxy(function () {}, {get: (t, p) => p === Symbol.toPrimitive ? (() => '') : noop, apply: () => noop});
const AP = new Proxy({}, {get: (t, p) => p === 'i18n' ? i18n : p === 't' ? (k => k) : p === 'esc' ? (s => String(s)) : noop});
const dir = path.join(root, 'adpilot/api/static/ext');
for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.js')).sort()) {
  cur = f;
  const code = fs.readFileSync(path.join(dir, f), 'utf8');
  const win = {AdPilot: AP, document, location: {search: '', hash: '', href: '', pathname: '/app'},
               history: {replaceState() {}}, addEventListener() {}, setTimeout() {},
               matchMedia: () => ({matches: false}), localStorage: {getItem() { return null; }, setItem() {}}, navigator: {}};
  try {
    new Function('window', 'document', 'AdPilot', 'location', 'history', 'localStorage', 'navigator', 'setTimeout', 'setInterval', code)(
      win, document, AP, win.location, win.history, win.localStorage, {}, () => 0, () => 0);
  } catch (e) { /* the string tables are registered before any DOM work */ }
}
process.stdout.write(JSON.stringify(out));
"""

_START = r"(?:^|[.!?:;—…]\s+|«\s*|„|\()"

INFORMAL = {
    "el": [
        r"(?<!\w)(?:σου|εσύ|Εσύ|σένα)(?!\w)",
        r"(?<!\w)(?:μπορείς|θέλεις|έχεις|είσαι|χρειάζεσαι|βλέπεις|ξέρεις|κάνεις|πρέπει να \w+εις)(?!\w)",
        r"(?<!\w)(?:Πρόσθεσε|Δοκίμασε|Επίλεξε|Διάλεξε|Γράψε|Κάνε|Δες|Βάλε|Πάτα|Πάτησε|Ξαναδοκίμασε|Ανανέωσε|"
        r"Αναβάθμισε|Περίμενε|Φόρτωσε|Επικόλλησε|Όρισε|Σύνδεσε|Άνοιξε|Αντίγραψε|Κατέβασε|Δημοσίευσε|Διάγραψε|"
        r"Συμπλήρωσε|Χρησιμοποίησε|Έλεγξε|Επανασύνδεσε|Ακύρωσε|Επιβεβαίωσε|Άλλαξε|Μετακίνησε|Ξεκίνα|Συνέχισε|"
        r"Αγόρασε|Προγραμμάτισε|Στείλε|Ζήτησε|Προσκάλεσε|Αφαίρεσε|Ενεργοποίησε|Ρύθμισε|Δώσε|Ανέβασε|Κράτα|"
        r"Άφησε|Δημιούργησε|Σύρε|Περιέγραψε|Μοιράσου|Φύλαξε|Αναζήτησε|Ζήτα|Πες|Ρώτα)(?!\w)",
    ],
    "de": [
        r"\b(?:du|dich|dir|dein\w*|Du|Dich|Dir|Dein\w*|deins)\b",
        r"\b(?:kannst|hast|bist|möchtest|willst|musst|wirst|brauchst|siehst|findest|bekommst|erhältst|"
        r"verwendest|gibst|klickst|wählst|lädst|speicherst|veröffentlichst|verbindest|erstellst|änderst)\b",
        _START + r"(?:Füge|Verwende|Wähle|Gib|Lade|Prüfe|Klicke|Öffne|Melde|Verbinde|Speichere|Lösche|Nutze|"
        r"Probiere|Warte|Erstelle|Lege|Kopiere|Ändere|Aktiviere|Starte|Schau|Sieh|Trage|Bestätige|Tippe|Mach|"
        r"Halte|Setze|Entferne|Wechsle|Aktualisiere|Teile|Schreibe|Ziehe|Lies|Frag|Erhöhe|Kaufe|Beschreibe|"
        r"Drücke|Stelle|Erzeuge|Schließe|Ordne|Bewahre|Tritt|Ergänze|Wende|Korrigiere|Erfasse|Lass|Hol|Gehe|"
        r"Sende|Buche|Zahle|Kündige|Bring)\b(?!\s+Sie\b)",
        r"\b(?:füge|wähle|klicke|lade|speichere|prüfe|öffne|verbinde|gib|lege|kaufe|wechsle|frag|sieh|schau|"
        r"warte)\b(?!\s+Sie\b)",
    ],
    "fr": [
        r"\b(?:tu|toi|ta|tes|te|Tu|Toi|Ta|Tes)\b",  # "ton" is also the noun "tone"
        r"(?<!\w)[Tt][’'](?=\w)",
        _START + r"(?:Ajoute|Choisis|Essaie|Clique|Vérifie|Réessaie|Connecte|Ouvre|Colle|Saisis|Attends|"
        r"Sélectionne|Crée|Patiente|Va|Fais|Mets|Indique|Renseigne|Demande|Contacte|Écris|Regarde|Glisse|"
        r"Réduis|Augmente|Achète|Coche|Tape|Envoie|Vois|Reconnecte|Rafraîchis)\b",
    ],
    "ro": [
        r"(?<!\w)(?:dumneavoastră|Dumneavoastră|vă|Vă|v-|puteți|aveți|sunteți|doriți|Puteți|Aveți)(?!\w)",
        _START + r"\w+(?:ați|eți|iți)(?!\w)",
    ],
}


def _dump(root: Path) -> dict:
    out = subprocess.run(["node", "-e", _DUMP, str(root)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


# Statutory labels keep the exact wording of the Official Journal in each language,
# whatever the register of the surrounding table (the CRD Art. 11a withdrawal button).
def _statutory(lang: str) -> dict:
    from adpilot import company

    return {"bill.withdraw": company.WITHDRAW_LABEL[lang]}


def _offenders(tables: dict, lang: str) -> list:
    bad = []
    statutory = _statutory(lang)
    for key, entry in tables[lang].items():
        text = entry["v"]
        if statutory.get(key) == text:
            continue
        if any(re.search(p, text) for p in INFORMAL[lang]):
            bad.append(f"{entry['src']} {key}: {text}")
    return bad


@pytest.fixture(scope="module")
def tables():
    return _dump(ROOT)


def test_the_dump_sees_the_studio_and_the_extension_tables(tables):
    assert set(tables) >= {"en", "ro", "el", "fr", "de"}
    sources = {e["src"] for e in tables["de"].values()}
    assert "studio.html" in sources and "40-publish.js" in sources and "90-ops.js" in sources
    assert len(tables["el"]) > 1000 and len(tables["de"]) > 1000


@pytest.mark.parametrize("lang", ["el", "de", "fr", "ro"])
def test_every_string_uses_one_form_of_address(tables, lang):
    bad = _offenders(tables, lang)
    assert not bad, f"{len(bad)} {lang} strings break the register:\n" + "\n".join(bad[:40])


def test_formal_address_is_actually_used(tables):
    # A table with no address at all would pass the scan above: check the formal forms are there.
    el = sum(bool(re.search(r"(?<!\w)σας(?!\w)|\w+(?:στε|ξτε|ψτε|είτε|ετε)(?!\w)", e["v"])) for e in tables["el"].values())
    de = sum(bool(re.search(r"\bSie\b|\bIhr\w*\b", e["v"])) for e in tables["de"].values())
    fr = sum(bool(re.search(r"\b(?:vous|votre|vos|Vous|Votre|Vos)\b", e["v"])) for e in tables["fr"].values())
    assert el > 150 and de > 150 and fr > 100
    assert tables["el"]["common.confirm"]["v"] != tables["en"]["common.confirm"]["v"]
    assert tables["de"]["common.confirm"]["v"] == "Sind Sie sicher?"


def test_only_the_verbatim_statutory_label_is_exempt(tables):
    for lang in ("ro", "el", "fr", "de"):
        for key, label in _statutory(lang).items():
            assert tables[lang][key]["v"] == label, (lang, key)
    assert _offenders({"ro": {"bill.withdraw": {"v": "Puteți renunța", "src": "x"}}}, "ro")
