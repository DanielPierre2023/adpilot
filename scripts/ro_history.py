"""Look up only the two avatar models in the original QA window.

No user media, filenames from the provider, URLs or job identifiers in logs.
Only reuse existing provider URLs after verifying the complete fixture.
"""
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit

from scripts import ro_pairs, ro_exchange as ex
from adpilot.providers import video_router as vr
from adpilot.video.fetch import fetch_media

SIZES = (141428, 186266, 46210, 187108, 196548, 172844)
BATCH = "3aa5b6b37cadb0365ea5f27fe99b6c063f8511d713d9be16bf4feee96fdf24fd"


def trusted(url):
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and not p.username and not p.password
                and p.port in (None, 443) and p.hostname is not None
                and p.hostname.endswith((".wavespeed.ai", ".wavespeed.cloud"))
                and not p.fragment)
    except (ValueError, TypeError):
        return False


def assets(obj, depth=0):
    if depth > 4:
        return
    if isinstance(obj, str) and obj.lstrip().startswith(("{", "[")):
        try:
            obj = json.loads(obj)
        except ValueError:
            return
    if isinstance(obj, list):
        for v in obj[:20]:
            yield from assets(v, depth+1)
    if not isinstance(obj, dict):
        return
    for name, val in obj.items():
        name = name.lower()
        if name in ("image", "audio", "image_url", "audio_url") and isinstance(val, str):
            yield name.split("_")[0], val
        elif name in ("input", "inputs", "request", "request_body", "parameters", "params",
                      "payload", "input_data", "request_data", "arguments", "data"):
            yield from assets(val, depth+1)


def resolve(key):
    provider = vr.WaveSpeedProvider()
    groups = {n: {} for n in SIZES}
    seen = set()
    count = details = fields = 0
    until = time.monotonic() + 180

    def request(method, path, body=None):
        if time.monotonic() > until:
            raise TimeoutError
        status, reply = vr._http(method, provider.BASE + path, headers=provider._hdr(key),
                                 json_body=body, timeout=15)
        if status != 200 or not isinstance(reply, dict) or reply.get('code') != 200:
            raise ValueError
        return reply["data"]

    for tier, model in ro_pairs._MODELS:
        listing = request('POST', '/predictions', {
            "page": 1, "page_size": 100, "model_uuid": model, "status": "completed",
            "start_time": "2026-12-22", "end_time": "2026-12-25"})
        for row in listing["items"][:30]:
            ident = row.get("id", "")
            if (row.get("model") != model or row.get("status") != "completed"
                    or not re.fullmatch(r"[a-zA-Z0-9-]{8,64}", ident)):
                continue
            count += 1
            links = list(assets(row))
            try:
                detail = request("GET", "/predictions/" + ident + "/result")
                if (detail.get("id") == ident and detail.get("status") == "completed"
                        and detail.get("model") == model):
                    details += 1
                    links.extend(assets(detail))
            except Exception:
                pass
            if not links:
                try:
                    exact = request("POST", "/predictions", {"page":1,"page_size":1,"uuid":ident})
                    for item in exact["items"]:
                        if item.get("id") == ident and item.get("model") == model:
                            links.extend(assets(item))
                except Exception:
                    pass
            for kind, url in links:
                if url in seen:
                    continue
                seen.add(url)
                fields += 1
                if not trusted(url) or time.monotonic() > until:
                    continue
                try:
                    data = fetch_media(url, timeout=8, max_bytes=200000, max_redirects=0, deadline=12)
                except Exception:
                    continue
                if len(data) in (SIZES[-1:] if kind == "audio" else SIZES[:-1]):
                    group = groups[len(data)]
                    if len(group) < 6:
                        group[data] = url
            if all(groups.values()):
                for parts in itertools.islice(itertools.product(*groups.values()), 2000):
                    if hashlib.sha256(b"".join(parts)).hexdigest() == BATCH:
                        print("Verified the complete six-file reference set.")
                        return [groups[len(data)][data] for data in parts], parts
        print(tier, "cumulative jobs / details / input links / candidate sizes:",
              count, details, fields, sum(bool(g) for g in groups.values()), flush=True)
    raise ValueError("Reference set incomplete")


def prepare(root):
    key = os.environ.pop("STAGING_WAVESPEED_API_KEY")
    urls, files = resolve(key)
    folder = root / "inputs"
    folder.mkdir()
    for name, data in zip(ex.NAMES, files, strict=True):
        (folder / name).write_bytes(data)
    ro_pairs._inputs(folder)
    (root / "matched.json").write_text(json.dumps(urls))
    if ex.api("ref/heads/" + ex.BRANCH)["object"]["sha"] != os.environ["GITHUB_SHA"]:
        raise ValueError


if __name__ == "__main__":
    os.umask(0o077)
    if (os.getenv('GITHUB_REPOSITORY') != ex.REPO or os.getenv('GITHUB_REF') != 'refs/heads/' + ex.BRANCH
            or os.getenv('GITHUB_RUN_ATTEMPT') != '1' or os.getenv('GITHUB_EVENT_NAME') != 'push'):
        sys.exit("Outside approved run")
    try:
        prepare(Path(os.environ["RUNNER_TEMP"]) / "paired")
    except Exception as exc:
        sys.exit(f"Could not verify the complete set ({type(exc).__name__}). No renders requested.")
