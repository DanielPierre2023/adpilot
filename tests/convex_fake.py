"""An in-memory stand-in for the Convex deployment behind :class:`ConvexStore`.

Only the generic records + counters functions (``convex/records.ts``) are served,
with the same semantics: every mutation runs under one lock, as a Convex mutation
is one serializable transaction. Nothing goes over the network: ``_call`` is
replaced, so the real ``ConvexStore`` record/counter methods (name checks, error
mapping) are what the tests exercise.
"""
from __future__ import annotations

import copy
import threading
import time

from adpilot.store.convex_store import ConvexError, ConvexStore


class FakeConvexStore(ConvexStore):
    def __init__(self):                              # no HTTP client, no deployment URL
        self.url = "https://fake-deployment.convex.cloud"
        self.auth = ""
        self.backend_key = ""
        self._lock = threading.Lock()
        self._records: dict = {}
        self._counters: dict = {}
        self.calls = 0

    # the transport: dispatch to the in-memory functions
    def _call(self, kind, path, args):
        fn = getattr(self, "_fn_" + path.replace(":", "_"), None)
        if fn is None:
            raise ConvexError(f"Could not find public function {path}", kind="function_missing")
        with self._lock:
            self.calls += 1
            return copy.deepcopy(fn(dict(args or {})))

    # records.ts
    def _fn_records_putRecord(self, a):
        self._records[(a["accountId"], a["collection"], a["rid"])] = copy.deepcopy(a["data"])
        return None

    def _fn_records_getRecord(self, a):
        return self._records.get((a["accountId"], a["collection"], a["rid"]))

    def _rows(self, collection, account, where):
        out = []
        for (acct, coll, _rid), rec in self._records.items():
            if coll != collection or (account is not None and acct != account):
                continue
            if all(rec.get(k) == v for k, v in (where or {}).items()):
                out.append(rec)
        return sorted(out, key=lambda r: float(r.get("updatedAt") or 0), reverse=True)

    def _fn_records_listRecords(self, a):
        return self._rows(a["collection"], a["accountId"], a.get("where"))[: a.get("limit") or 200]

    def _fn_records_listAllRecords(self, a):
        return self._rows(a["collection"], None, a.get("where"))[: a.get("limit") or 200]

    def _fn_records_deleteRecord(self, a):
        return self._records.pop((a["accountId"], a["collection"], a["rid"]), None) is not None

    def _ctr(self, a):
        return self._counters.setdefault((a["accountId"], a["collection"], a["rid"]), {})

    def _fn_records_getCounters(self, a):
        return dict(self._counters.get((a["accountId"], a["collection"], a["rid"])) or {})

    def _fn_records_addCounter(self, a):
        values = self._ctr(a)
        nxt = (values.get(a["field"]) or 0) + a["delta"]
        if a.get("floor") is not None and nxt < a["floor"]:
            raise ConvexError(f"insufficient balance: {a['field']} available={values.get(a['field']) or 0}")
        values[a["field"]] = nxt
        time.sleep(0)                                  # let other threads interleave between calls
        return nxt

    def _fn_records_setCounter(self, a):
        values = self._ctr(a)
        if a.get("onlyIfAbsent") and a["field"] in values:
            return values[a["field"]]
        values[a["field"]] = a["value"]
        return a["value"]

    def _fn_records_drawDown(self, a):
        values = self._ctr(a)
        avail = sum(max(0, values.get(f) or 0) for f in a["fields"])
        if avail < a["amount"]:
            raise ConvexError(f"insufficient balance: available={avail}")
        taken, left = {}, a["amount"]
        for f in a["fields"]:
            t = min(max(0, values.get(f) or 0), left)
            if t:
                values[f] = (values.get(f) or 0) - t
            taken[f] = t
            left -= t
        return taken
