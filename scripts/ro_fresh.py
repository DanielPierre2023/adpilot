"""Private approval for a verified four-picture, single-take comparison.

Only the signed encrypted upload authorizes a batch. Keep signatures, content
digests, media and account information off the branch and out of logs.
"""
from decimal import Decimal
import hashlib
import time
from urllib.parse import urlsplit
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from adpilot.providers import video_router as vr
from scripts import ro_exchange as ex, ro_pairs as pairs


def response(status, reply, report):
    report['http'] = int(status)
    code = reply.get('code') if isinstance(reply, dict) else None
    report['code'] = code if type(code) == int else None
    if status != 200 or code != 200 or not isinstance(reply.get('data'), dict):
        raise ValueError
    return reply['data']


def upload(provider, data, mime, key, report):
    ext = {'image/webp':'webp', 'audio/wav':'wav'}[mime]
    name = ('twin.' if ext=='webp' else 'speech.')+ext
    # Fresh links are only returned to the same API. Never fetch them locally.
    for retry in range(3):
        status, reply = vr._http_bytes('POST', provider.BASE+'/media/upload/binary',
                                      headers={'Authorization':'Bearer '+key, 'Content-Type':mime,
                                               'file':name}, data=data, timeout=60)
        if status in (429, 502, 503, 504) and retry < 2:
            time.sleep(8*(retry+1))
            continue
        break
    obj = response(status, reply, report)
    url = obj['download_url']
    p = urlsplit(url)
    if (p.scheme != 'https' or not p.hostname or p.username or p.password or p.fragment
            or p.port not in (443,None) or not p.path or len(url)>4096):
        raise ValueError
    return url


def binding(root):
    contents = [(root/'inputs'/name).read_bytes() for name in ex.NAMES]
    return (ex.context()+b'/private-review/4-infinitetalk-fast/0.40-USD/'
            + b''.join(hashlib.sha256(c).digest() for c in contents))


def verify(root, review):
    public=ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),bytes.fromhex(ex.VERIFY))
    public.verify(bytes.fromhex(review), binding(root), ec.ECDSA(hashes.SHA256()))


def render(root,key):
    folder,output=root/'inputs',root/'outputs'
    verify(root,(folder/'review').read_text())
    audio,photos=pairs._inputs(folder)
    directions=pairs.scenes(photos)
    provider=vr.WaveSpeedProvider()
    opening=pairs._balance(provider,key)
    if opening<Decimal("0.28"):
        raise ValueError
    report={}
    links=[upload(provider,photo,'image/webp',key,report) for photo in photos]
    links.append(upload(provider,audio,'audio/wav',key,report))
    if len(set(links))!=5:
        raise ValueError
    # The speech was paid in a previous job. No new speech requests are allowed.
    try:
        pairs.run(folder,output,key,matched=links,directions=directions,seconds=4,before=opening,
                  speech_reserve=Decimal("0"))
    finally:
        output.mkdir(exist_ok=True)
        (output/'speech.wav').write_bytes(audio)
