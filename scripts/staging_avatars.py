"""Private staging only. Use disposable geometric images, no speech or providers."""
import base64
import io
import os
import secrets
import time

from PIL import Image

from scripts import staging_acceptance as qa


def picture(index):
    buf = io.BytesIO()
    Image.new("RGB", (384, 512), (20 * index, 80, 110)).save(buf, "WEBP", lossless=True)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


def run():
    from adpilot import auth, gallery, twin
    from adpilot.store import get_store

    store = get_store()
    qa.check(os.environ["CONVEX_URL"] == qa.DEV and store.url == qa.DEV, "isolated dev store")
    seed = os.environ["QA_SEED"]
    login = qa.identity(seed, "a")
    user = auth.login(**login)
    aid = user["accountId"]
    qa.check(user["name"] == "AdPilot QA a" and user["role"] == "owner"
             and not user.get("platformAdmin") and aid == os.environ["QA_OWNER"], "synthetic owner")
    tid = "tw" + secrets.token_hex(10)
    path = "/twins/" + tid
    url = path + "/appearance"
    qa.check(not store.get_record(twin.TWINS, tid, aid), "unused fixture id")
    # Synthetic test double only. No identity, recording, voice or provider ID.
    twin._put(dict(name="QA geometry", status="ready", language="ro", looks=[],
                   consent={}, voice={"status": "none"}, createdAt=time.time()), tid, aid)
    try:
        password = os.environ["QA_PASSWORD"]
        with qa.session(password) as a, qa.session(password) as b:
            qa.call(a, "/auth/login", login)
            qa.call(b, "/auth/login", qa.identity(seed, "b"))
            qa.call(b, path, expected=404)
            qa.call(b, url, {"action": "remove"}, expected=404)
            qa.call(a, url, {"action": "import", "image": picture(0)}, expected=409)
            before = qa.call(a, url, {"action": "replace", "image": picture(1), "authorized": True})
            original = before["portrait"]["image_id"]
            qa.check(store.get_image(original), "durable portrait")
            for i in range(5):
                result = qa.call(a, url, {"action": "import", "image": picture(i+2),
                                          "authorized": True, "name": f"QA {i}"})
            ids = [row["image_id"] for row in result["looks"]]
            qa.check(len(set(ids)) == 5 and all(store.get_image(mid) for mid in ids), "five durable looks")
            qa.call(a, url, {"action": "default", "selected": ids[2]})
            qa.call(a, url, {"action": "remove", "selected": original})
            saved = qa.call(a, path)
            qa.check(not saved["portrait"]["image_id"] and saved["default_look_id"] == ids[2]
                     and saved["voice"] == before["voice"] and saved["consent"] == before["consent"]
                     and [row["image_id"] for row in saved["looks"]] == ids, "preserved twin")
            qa.check(not store.get_image(original) and not gallery.owner_lookup(original)[0],
                     "deleted portrait and ownership")
            qa.check(all(gallery.owner_of(mid) == aid for mid in ids), "appearance owners")
            qa.check(b.get(saved["looks"][0]["url"]).status_code in (403, 404), "foreign file denial")
            print("PASS five durable imports, portrait removal, default, isolation and retained looks")
    finally:
        record = twin.get(aid, tid) or {}
        media = [record.get("portraitId")] + [x.get("imageId") for x in record.get("looks", [])]
        owned = [mid for mid in media if mid and gallery.owner_of(mid) == aid]
        count = gallery.erase_media(owned, aid)
        store.delete_record(twin.TWINS, tid, aid)
        qa.check(count == len(owned) and not twin.get(aid, tid), "fixture cleanup")


if __name__ == "__main__":
    run()
