"""Client contact (name, email, language) — validated server-side and shown to the team."""
from __future__ import annotations

import pytest

from adpilot import clients
from tests.test_agency_portal import _brand, _plan, env  # noqa: F401  (fixture)


def test_contact_fields_are_stored_validated_and_returned(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    r = owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme-shoes"], "contactName": "  Jane  Doe ",
                                            "contactEmail": "Jane@Acme.COM", "contactLang": "ro"})
    assert r.status_code == 200, r.text
    c = r.json()
    assert c["contactName"] == "Jane  Doe" and c["contactEmail"] == "jane@acme.com" and c["contactLang"] == "ro"
    # the list shows the same contact
    row = owner.get("/agency/clients").json()["clients"][0]
    assert (row["contactEmail"], row["contactLang"]) == ("jane@acme.com", "ro")
    # updates: each field alone; bad values refused
    assert owner.put(f"/agency/clients/{c['id']}", json={"contactLang": "de-AT"}).json()["contactLang"] == "de"
    assert owner.put(f"/agency/clients/{c['id']}", json={"contactLang": "xx"}).status_code == 400
    assert owner.put(f"/agency/clients/{c['id']}", json={"contactEmail": "not-an-email"}).status_code == 400
    assert owner.put(f"/agency/clients/{c['id']}", json={"contactEmail": "a@b.c"}).status_code == 400
    assert owner.put(f"/agency/clients/{c['id']}", json={"contactEmail": ""}).json()["contactEmail"] == ""
    assert owner.post("/agency/clients", json={"name": "Bolt", "contactLang": "jp"}).status_code == 400


def test_language_defaults_to_english_including_for_old_records(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    c = owner.post("/agency/clients", json={"name": "Acme"}).json()
    assert c["contactLang"] == "en" and c["contactEmail"] == ""
    # a client saved before the field existed
    from adpilot.store import get_store

    rec = dict(get_store().get_record(clients.CLIENTS, c["id"], aid))
    rec.pop("contactLang", None)
    get_store().put_record(clients.CLIENTS, c["id"], rec, aid)
    assert clients.public(clients.get_client(aid, c["id"]))["contactLang"] == "en"


@pytest.mark.parametrize("value,expected", [("", "en"), ("EL", "el"), ("fr-FR", "fr"), (None, "en")])
def test_clean_lang(value, expected):
    assert clients._clean_lang(value) == expected


def test_clean_lang_refuses_unknown():
    with pytest.raises(clients.ClientError):
        clients._clean_lang("it")
