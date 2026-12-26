"""Private staging comparison. The caller authorizes one batch and secures its I/O.

Never invoke on import or from the production queue. Only reuse verified provider URLs to the
original WebPs and one verified fresh WAV. A balance delta is account-wide, not a job invoice.
"""
import io
import json
import time
import wave
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from decimal import Decimal
from pathlib import Path

from PIL import Image

from adpilot.providers import catalog, video_router as vr
from adpilot.twin import direction as cues, framing
from adpilot.video.fetch import fetch_media


_LOOKS = (("01-News", "desk"), ("02-Cafe", "cafe"), ("03-Full-body", "wide"),
          ("05-Podcast", "podcast"))
_MODELS = (("economy", "wavespeed-ai/infinitetalk-fast"),)
_LIMIT = Decimal("0.40")  # Four outputs only, no new speech.
_RESERVE = {"economy": Decimal("0.06")}
_IN_FLIGHT = 3


def _inputs(folder):
    def read(name, limit):
        path = folder / name
        if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= limit:
            raise ValueError
        return path.read_bytes()

    audio = read("speech.wav", 200_000)
    with wave.open(io.BytesIO(audio), "rb") as wav:
        if ((wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes())
                != (1, 2, 24000, 80400) or len(wav.readframes(80400)) != 160800):
            raise ValueError
    pictures = []
    for stem, _ in _LOOKS:
        data = read(stem + ".webp", 8_000_000)
        with Image.open(io.BytesIO(data), formats=["WEBP"]) as im:
            if im.size != (1536, 2048) or im.is_animated:
                raise ValueError
            im.load()
        pictures.append(data)
    if len(set(pictures)) != len(_LOOKS):
        raise ValueError
    return audio, pictures


def _balance(provider, key):
    status, body = vr._http("GET", provider.BASE + "/balance",
                            headers=provider._hdr(key), timeout=12)
    if status != 200 or not isinstance(body, dict) or body.get("code") != 200:
        raise ValueError
    amount = Decimal(str(body["data"]["balance"]))
    if not amount.is_finite() or amount < 0:
        raise ValueError
    return amount


def _collect(provider, job, key, path, deadline):
    # Poll the accepted prediction only. No fallback or automatic resubmission.
    read_failures = 0
    for _ in range(240):
        if time.monotonic() >= deadline:
            return "timed_out"
        try:
            result = provider.poll(job, key)
        except Exception:
            read_failures += 1
            if read_failures > 4:
                return "poll_read_failed"
            time.sleep(8)
            continue
        if result.state == "done":
            try:
                data = fetch_media(result.url, timeout=30, max_bytes=48 * 1024 * 1024, deadline=60)
            except Exception:
                read_failures += 1
                if read_failures > 4:
                    return "download_failed"
                time.sleep(8)
                continue
            if len(data) < 1024 or data[4:8] != b"ftyp":
                return "invalid_video"
            with path.open("xb") as f:
                f.write(data)
            return "complete"
        if result.state != "pending":
            return "failed"
        time.sleep(7)
    return "timed_out"


def scenes(photos):
    result = []
    for (stem, mode), picture in zip(_LOOKS, photos, strict=True):
        scene = {"text": "Bună dimineața! Mă plimb prin Micro 3.", "render": {}, "lookId": stem}
        twin = {"looks": [{"imageId": stem, "status": "ready"}]}
        framing.pin(scene, twin, stem, picture)
        if cues.pinned(scene, twin) != mode:
            raise ValueError("Unexpected automatic motion choice")
        result.append(scene)
    return result


def payload(provider, model, image, audio, scene):
    from adpilot.twin.scripts import _talk_prompt
    prompt = _talk_prompt(scene, "ro", model=model, rung="economy")
    return provider.twin_avatar_body(model, image, audio, prompt, "9:16",
                                     restrained=cues.restrained(scene, "ro", model=model))


def run(inputs: Path, outputs: Path, key: str, *, matched: list[str], seconds: int,
        before: Decimal, speech_reserve: Decimal, directions, plan_only=False) -> dict:
    """One batch per fresh output directory. Keep status.json on partial failure."""
    outputs.mkdir(mode=0o700, parents=True, exist_ok=True)
    if outputs.is_symlink() or any(outputs.iterdir()):
        raise RuntimeError("A fresh private output directory is required.")
    status = outputs / "status.json"
    status.touch(mode=0o600, exist_ok=False)
    report = {"state": "checking", "jobs": {}, "budget_usd": str(_LIMIT),
              "quoted_usd": "0", "observed_balance_drop_usd": None}
    jobs = report["jobs"]
    deadline = time.monotonic() + 28 * 60

    def save():
        temp = outputs / ".status.tmp"
        temp.write_text(json.dumps(report, sort_keys=True), encoding="utf-8")
        temp.replace(status)

    try:
        if not key or not key.strip():
            raise ValueError
        _inputs(inputs)
        if not (seconds == 4 and speech_reserve == 0 and before > 0):
            raise ValueError
        for tier, model in _MODELS:
            complexity = "simple"
            price = Decimal(str(catalog.usd("avatar", complexity, seconds)))
            if (catalog.pick("avatar", complexity).id != model
                    or not price.is_finite() or not 0 < price <= Decimal("0.60")):
                raise ValueError
            for stem, direction in _LOOKS:
                i = int(stem[:2])
                jobs[f"{i:02}-{tier}.mp4"] = dict(state="waiting", quoted_usd=str(price),
                                                 direction=direction, model=model)
        report["quoted_usd"] = str(sum(Decimal(item["quoted_usd"]) for item in jobs.values()))
        reserves = {name: _RESERVE[name[3:-4]] for name in jobs}
        required = sum(reserves.values())
        if required > _LIMIT:
            raise ValueError
        report["state"] = "balance_check"
        save()
        provider = vr.WaveSpeedProvider()
        opening = _balance(provider, key)
        if opening <= 0 or not 0 <= before-opening <= speech_reserve:
            raise ValueError
        report["state"] = "quote"
        save()
        if len(jobs) != 4 or len(matched) != 5 or len(set(matched)) != 5:
            raise ValueError
        photos, audio_url = matched[:-1], matched[-1]
        bodies = {}
        for name, item in jobs.items():
            i = next(i for i, (stem, _) in enumerate(_LOOKS) if stem[:2] == name[:2])
            body = payload(provider, item["model"], photos[i], audio_url, directions[i])
            if (cues.pinned(directions[i]) != item["direction"] or set(body) != {"prompt","audio","image"}
                    or "Speak Romanian in sync" not in body["prompt"] or "fully together" not in body["prompt"] or len(body["prompt"]) > 1000):
                raise ValueError
            if body.get("audio") != audio_url or body.get("image") != photos[i]:
                raise ValueError
            for attempt in range(3):
                code, reply = vr._http("POST", provider.BASE + "/model/price", headers=provider._hdr(key),
                                       json_body={"model_id": item["model"], "input": body}, timeout=30)
                if isinstance(reply, dict) and reply.get("code") in (4006,4007) and attempt < 2:
                    time.sleep(6)
                    continue
                break
            if code != 200 or reply["code"] != 200:
                raise ValueError
            data = reply["data"]
            price = Decimal(str(data["price"]))
            net = Decimal(str(data["discounted_price"]))
            if (data["currency"] != "USD" or data["model_id"] != item["model"]
                    or not price.is_finite() or not net.is_finite()
                    or not 0 < price <= Decimal("1.00") or not 0 <= net <= price):
                raise ValueError
            reserves[name] = max(price, Decimal(item["quoted_usd"]))
            bodies[name] = body
            item["quoted_usd"] = str(net)
        report["quoted_usd"] = str(sum(Decimal(item["quoted_usd"]) for item in jobs.values()))
        required = sum(reserves.values())
        # Small headroom for account-side rounding, only when already funded.
        if required + Decimal("0.04") <= min(opening, _LIMIT-speech_reserve):
            reserves = {name: v + Decimal("0.01") for name, v in reserves.items()}
            required = sum(reserves.values())
        report["reserved_usd"] = str(required)
        report['total_reserved_usd'] = str(required + speech_reserve)
        if required > min(_LIMIT-speech_reserve, opening, Decimal("0.40")):
            raise ValueError
        if plan_only:
            report["state"] = "quoted"
            save()
            return report
        remaining = sorted(jobs)
        pending = {}
        stopped = False

        def check_spend():
            current = _balance(provider, key)
            drop = opening - current
            report["observed_balance_drop_usd"] = str(drop)
            # Refuse unexpected balance changes, including top-ups. Keep the
            # full allowance reserved even if a deduction hasn't appeared yet.
            outstanding = sum(reserves[n] for n in remaining)
            reserved = required - outstanding
            report["total_balance_drop_usd"] = str(before-current)
            if (not 0 <= drop <= reserved+speech_reserve-(before-opening)
                    or current < outstanding or not 0 <= before-current <= _LIMIT):
                raise ValueError

        with ThreadPoolExecutor(max_workers=_IN_FLIGHT) as pool:
            while pending or (remaining and not stopped):
                # Submission and budget checks stay serial. Only result reads overlap.
                while (remaining and not stopped and len(pending) < _IN_FLIGHT
                       and not any(f.done() for f in pending)):
                    name = remaining[0]
                    item = jobs[name]
                    try:
                        if time.monotonic() >= deadline - 120:
                            raise TimeoutError
                        body = bodies[name]
                        check_spend()
                        report["state"] = "running"
                        item["state"] = "submitting"
                        remaining.pop(0)
                        save()
                        job = provider._submit_json(item["model"], body, key)
                        pending[pool.submit(_collect, provider, job, key, outputs / name, deadline)] = name
                        item["state"] = "polling"
                    except Exception:
                        item["state"] = "submission_uncertain" if item["state"] == "submitting" else "blocked"
                        stopped = True
                    save()
                if pending:
                    done, _ = wait(pending, return_when=FIRST_COMPLETED)
                    for future in done:
                        item = jobs[pending.pop(future)]
                        try:
                            item["state"] = future.result()
                        except Exception:
                            item["state"] = "collection_failed"
                        stopped |= item["state"] != "complete"
                        save()
        check_spend()
        if stopped:
            raise ValueError
        report["state"] = "complete"
        save()
        return report
    except Exception as exc:
        report["stopped_at"] = report["state"]
        report["reason"] = type(exc).__name__
        report["state"] = "incomplete"
        save()
        raise RuntimeError("Paired check incomplete. Review status before any further work.") from None
