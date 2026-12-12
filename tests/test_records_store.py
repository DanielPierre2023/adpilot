"""Generic tenant-scoped records + atomic counters (adpilot/store/records.py)."""
from __future__ import annotations

import threading

import pytest

from adpilot.store import InsufficientBalance, PLATFORM, RecordError
from adpilot.store.base import Store
from adpilot.store.jsonstore import JSONStore


class KVOnlyStore(Store):
    """A custom store that implements only the settings KV: the base-class mixin
    must still provide the full records contract."""

    def __init__(self):
        self.kv = {}

    def save_campaign(self, campaign, account_id=None): ...
    def get_campaign(self, campaign_id, account_id=None): ...
    def list_campaigns(self, brand=None, account_id=None): return []
    def save_adset(self, adset, account_id=None): return ""
    def list_adsets(self, brand=None, account_id=None): return []
    def get_setting(self, key): return self.kv.get(key)
    def set_setting(self, key, value): self.kv[key] = value
    def list_settings(self): return dict(self.kv)
    def delete_setting(self, key): self.kv.pop(key, None)


@pytest.fixture(params=["json", "kv"])
def store(request, tmp_path):
    return JSONStore(tmp_path / "data") if request.param == "json" else KVOnlyStore()


def test_records_are_isolated_per_account(store):
    store.put_record("posts", "p1", {"caption": "A", "status": "pending"}, "acme")
    store.put_record("posts", "p1", {"caption": "B", "status": "pending"}, "globex")
    assert store.get_record("posts", "p1", "acme")["caption"] == "A"
    assert store.get_record("posts", "p1", "globex")["caption"] == "B"
    assert [r["caption"] for r in store.list_records("posts", "acme")] == ["A"]
    assert store.delete_record("posts", "p1", "globex") is True
    assert store.get_record("posts", "p1", "globex") is None
    assert store.get_record("posts", "p1", "acme")["caption"] == "A"     # untouched
    assert store.delete_record("posts", "p1", "globex") is False


def test_record_stamp_and_reserved_keys(store):
    rec = store.put_record("jobs", "j1", {"id": "spoof", "accountId": "evil", "x": 1}, "acme")
    assert rec["id"] == "j1" and rec["accountId"] == "acme" and rec["updatedAt"] > 0
    assert store.get_record("jobs", "j1", "acme") == rec


def test_none_account_is_house_and_platform_collection(store):
    store.put_record("cfg", "a", {"v": 1}, None)
    assert store.get_record("cfg", "a", "default")["v"] == 1
    store.put_record("stripe_events", "evt_1", {"t": "x"}, PLATFORM)
    assert store.get_record("stripe_events", "evt_1", PLATFORM)["t"] == "x"
    assert store.get_record("stripe_events", "evt_1", "default") is None


def test_where_limit_newest_first_and_list_all(store):
    for i in range(5):
        store.put_record("posts", f"p{i}", {"status": "pending" if i % 2 else "posted", "n": i}, "acme")
    store.put_record("posts", "q", {"status": "pending", "n": 99}, "globex")
    rows = store.list_records("posts", "acme", where={"status": "pending"})
    assert sorted(r["n"] for r in rows) == [1, 3]
    assert len(store.list_records("posts", "acme", limit=2)) == 2
    assert store.list_records("posts", "acme")[0]["n"] == 4            # newest first
    allp = store.list_all_records("posts", where={"status": "pending"})
    assert sorted(r["n"] for r in allp) == [1, 3, 99]


@pytest.mark.parametrize("bad", ["../x", "a/b", "", "..", "x" * 200])
def test_rejects_unsafe_record_ids(store, bad):
    with pytest.raises(RecordError):
        store.put_record("posts", bad, {}, "acme")


@pytest.mark.parametrize("bad", ["Posts", "../c", "a-b", ""])
def test_rejects_bad_collection_names(store, bad):
    with pytest.raises(RecordError):
        store.list_records(bad, "acme")


def test_rejects_bad_account_ids(store):
    with pytest.raises(RecordError):
        store.get_record("posts", "p", "../etc")


def test_counters_floor_and_draw_down(store):
    assert store.add_counter("ent", "bal", "inc", 10, "acme") == 10
    assert store.add_counter("ent", "bal", "inc", -4, "acme", floor=0) == 6
    with pytest.raises(InsufficientBalance):
        store.add_counter("ent", "bal", "inc", -7, "acme", floor=0)
    assert store.get_counters("ent", "bal", "acme")["inc"] == 6         # unchanged
    store.add_counter("ent", "bal", "pur", 5, "acme")
    taken = store.draw_down("ent", "bal", ["inc", "pur"], 8, "acme")
    assert taken == {"inc": 6, "pur": 2}
    assert store.get_counters("ent", "bal", "acme") == {"inc": 0, "pur": 3}
    with pytest.raises(InsufficientBalance):
        store.draw_down("ent", "bal", ["inc", "pur"], 4, "acme")
    assert store.get_counters("ent", "bal", "acme") == {"inc": 0, "pur": 3}
    assert store.get_counters("ent", "bal", "globex") == {}
    assert store.set_counter("ent", "bal", "pur", 50, "acme", only_if_absent=True) == 3
    assert store.set_counter("ent", "bal", "new", 7, "acme", only_if_absent=True) == 7


def test_json_counters_are_atomic_under_threads(tmp_path):
    store = JSONStore(tmp_path / "data")
    store.set_counter("ent", "bal", "c", 50, "acme")
    ok, short = [], []

    def worker():
        for _ in range(10):
            try:
                store.add_counter("ent", "bal", "c", -1, "acme", floor=0)
                ok.append(1)
            except InsufficientBalance:
                short.append(1)

    ts = [threading.Thread(target=worker) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(ok) == 50 and len(short) == 30
    assert store.get_counters("ent", "bal", "acme")["c"] == 0


def test_convex_store_calls_records_functions(monkeypatch):
    from adpilot.store import convex_store as cs

    calls = []

    class Resp:
        def __init__(self, value=None, err=None):
            self._v, self._e, self.status_code, self.text = value, err, 200, ""

        def json(self):
            if self._e:
                return {"status": "error", "errorMessage": self._e}
            return {"status": "success", "value": self._v}

    class Client:
        def post(self, url, json=None, headers=None):
            calls.append((url.rsplit("/", 1)[-1], json["path"], json["args"]))
            if json["path"] == "records:addCounter" and json["args"]["delta"] < -100:
                return Resp(err="Uncaught Error: insufficient balance: c available=1")
            return Resp(value={"ok": 1} if json["path"] == "records:getRecord" else 5)

    monkeypatch.setenv("ADPILOT_BACKEND_KEY", "k")
    s = cs.ConvexStore(url="https://x.convex.cloud")
    s._client = Client()
    s.put_record("posts", "p1", {"a": 1}, "Acme")
    kind, path, args = calls[-1]
    assert kind == "mutation" and path == "records:putRecord"
    assert args["accountId"] == "acme" and args["rid"] == "p1" and args["data"]["accountId"] == "acme"
    assert args["auth"] == "k"
    assert s.get_record("posts", "p1", None) == {"ok": 1}
    assert calls[-1][2]["accountId"] == "default"
    assert s.add_counter("ent", "b", "c", -1, "acme", floor=0) == 5
    assert calls[-1][2]["floor"] == 0
    with pytest.raises(InsufficientBalance):
        s.add_counter("ent", "b", "c", -1000, "acme", floor=0)
    with pytest.raises(RecordError):
        s.put_record("posts", "../x", {}, "acme")
