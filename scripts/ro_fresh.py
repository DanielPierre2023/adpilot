"""One private speech take, a separate signed review, then exactly five pairs."""
from decimal import Decimal
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import time
import wave

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

from adpilot.providers import catalog, video_router as vr
from adpilot.video.fetch import fetch_media
from scripts import ro_pairs as pairs, ro_exchange as ex, ro_history, ro_probe

VOICE = "heygen/voice/turbo"
SENTENCE = "Bună dimineața! Mă plimb prin Micro 3."
SPEECH_LIMIT = Decimal("0.10")


def quote(provider, key, model, body, report):
    for attempt in range(3):
        status, response = vr._http("POST", provider.BASE + "/model/price",
                                    headers=provider._hdr(key), timeout=30,
                                    json_body={"model_id":model, "input":body})
        if isinstance(response,dict) and response.get("code") in (4006,4007) and attempt<2:
            time.sleep(6)
            continue
        break
    data = ro_probe.response(status, response, report)
    price, net = (Decimal(str(data[k])) for k in ("price","discounted_price"))
    if (model != data["model_id"] or data["currency"] != "USD"
            or not price.is_finite() or not net.is_finite() or not 0 <= net <= price
            or not 0 < price <= SPEECH_LIMIT):
        raise ValueError
    return price, net


def voice_body(provider, reference):
    from adpilot.twin.scripts import spoken_text
    text = spoken_text({"language":"ro"}, {"text":SENTENCE})
    if text != "Bună dimineața! Mă plimb prin micro trei." or not reference:
        raise ValueError
    if catalog.pick("speech", "simple").id != VOICE:
        raise ValueError
    body = provider.speech_body(VOICE, text, "ro", reference_audio_url=reference)
    if body.get("reference_audio") != reference or body.get("language") != "ro":
        raise ValueError
    return body


def duration_unbounded(data):
    with wave.open(io.BytesIO(data),"rb") as wav:
        return wav.getnframes()/wav.getframerate()


def duration(data):
    with wave.open(io.BytesIO(data),"rb") as wav:
        if wav.getnchannels()!=1 or wav.getsampwidth()!=2 or not 16000<=wav.getframerate()<=48000:
            raise ValueError
        n=wav.getnframes()
        secs=n/wav.getframerate()
        if not 1.5<=secs<=6 or len(wav.readframes(n))!=2*n:
            raise ValueError
        return secs


def speak(root, key):
    out=root/"outputs"
    out.mkdir(mode=0o700)
    report={"state":"inputs", "model":VOICE}
    def save():
        (out/"take.json").write_text(json.dumps(report))
    def step(state):
        report["state"]=state
        save()
    try:
        provider=vr.WaveSpeedProvider()
        reference,photos=pairs._inputs(root/"inputs")
        if hashlib.sha256(b"".join(photos+[reference])).hexdigest()!=ro_history.BATCH:
            raise ValueError
        step("balance")
        opening=pairs._balance(provider,key)
        if opening < SPEECH_LIMIT:
            raise ValueError
        from scripts.ro_voice_result import pcm
        cached=root/'recovered.wav'
        reference_url=None
        if cached.exists():
            audio=cached.read_bytes()
            report['prior_speech']=True
            report["quoted_usd"]="0.005"
        else:
            report["prior_speech"]=False
            step("upload_reference")
            reference_url=ro_probe.upload(provider,reference,"audio/wav",key,report)
            body=voice_body(provider,reference_url)
            step("quote")
            price,net=quote(provider,key,VOICE,body,report)
            report.update(list_usd=str(price),quoted_usd=str(net))
            if price>Decimal("0.02"):
                raise ValueError
            step("submitting")
            # No retry or model fallback after submitting the paid voice request.
            job=provider._submit_json(VOICE,body,key)
            step("voice_pending")
            for _ in range(50):
                try:
                    result=provider.poll(job,key)
                except Exception:
                    time.sleep(4)
                    continue
                if result.state=="done":
                    if not str(result.url).startswith("https://"):
                        raise ValueError
                    break
                if result.state!="pending":
                    raise ValueError
                time.sleep(4)
            else:
                raise TimeoutError
            step("receive_speech")
            audio=fetch_media(result.url,timeout=20,deadline=36,max_bytes=3000000)
            step("decode")
            report["same_source_file"]=audio==reference
            audio=pcm(audio,report)
        (out/"speech.wav").write_bytes(audio)
        report["seconds"]=duration_unbounded(audio)
        step("validate_audio")
        if audio==pcm(reference,{}) or report.get("same_source_file"):
            report["same_as_reference"]=True
            raise ValueError
        secs=duration(audio)
        (out/"speech.wav").write_bytes(audio)
        report.update(seconds=secs)
        step("speech_cost")
        drop=opening-pairs._balance(provider,key)
        report["observed_drop_usd"]=str(drop)
        if not 0<=drop<=SPEECH_LIMIT:
            raise ValueError
        step("prepare_media")
        links=[ro_probe.upload(provider,im,"image/webp",key,report) for im in photos]
        links.append(ro_probe.upload(provider,audio,"audio/wav",key,report))
        if len(set(links))!=6 or reference_url in links:
            raise ValueError
        step("price_pairs")
        options=dict(matched=links, seconds=math.ceil(secs), before=opening, speech_reserve=SPEECH_LIMIT)
        plan=pairs.run(root/'inputs',root/'quoted',key,**options,plan_only=True)
        report["pairs_usd"]=plan["quoted_usd"]
        report["reserve_usd"]=plan["total_reserved_usd"]
        (root/'request.json').write_text(json.dumps(options,default=str))
        step("ready")
    except Exception as e:
        report["failure"]=type(e).__name__
        save()
        raise
    finally:
        ex.collect(root)
        (root/'results.bin').rename(root/'voice.bin')


def verify(root, message):
    expected="Romanian audio review approve "+os.environ["GITHUB_RUN_ID"]+" "
    if not message.startswith(expected):
        raise ValueError
    sig=bytes.fromhex(message[len(expected):].strip())
    msg="approve "+os.environ["GITHUB_RUN_ID"]
    digest=hashlib.sha256((root/'outputs'/'speech.wav').read_bytes()).digest()
    pub=ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),bytes.fromhex(ex.VERIFY))
    pub.verify(sig,ex.context()+b'/'+msg.encode()+b'/'+digest,ec.ECDSA(hashes.SHA256()))


def wait_for_review(root):
    # Read a signed acceptance of this exact take on the one-use QA branch.
    # A branch change is never checked out, and any other change cancels the batch.
    cutoff=time.monotonic()+1200
    while time.monotonic()<cutoff:
        try:
            head=ex.api("ref/heads/"+ex.BRANCH)["object"]["sha"]
        except Exception:
            time.sleep(8)
            continue
        if head==os.environ["GITHUB_SHA"]:
            time.sleep(8)
            continue
        commit=ex.api("commits/"+head)
        if [p['sha'] for p in commit['parents']]!=[os.environ["GITHUB_SHA"]]:
            raise ValueError
        verify(root,commit['message'])
        (root/'review').write_text(commit['message'])
        return
    raise TimeoutError


def render(root,key):
    verify(root,(root/'review').read_text())
    opts=json.loads((root/'request.json').read_text())
    for name in ('before','speech_reserve'):
        opts[name]=Decimal(opts[name])
    original=root/'outputs'
    original.rename(root/'take')
    try:
        pairs.run(root/'inputs',original,key,**opts)
    finally:
        original.mkdir(exist_ok=True)
        for f in ('take.json','speech.wav'):
            (original/f).write_bytes((root/'take'/f).read_bytes())
