"""One-use, private staging comparison. Only sealed data leaves this runner via CI."""
import io
import os
from pathlib import Path
import re
import sys
import time
import zipfile

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

RECEIVER = '621a9398d6d93b75905d5b44b2221e0212d040ab1c7efdc711164bb6e14a5d49'
BRANCH = 'qa/ro-paired-avatars-20261225'
REPO = 'DanielPierre2023/adpilot'
NAMES = ['01-News.webp', '02-Cafe.webp', '03-Full-body.webp', '04-Portrait.webp',
         '05-Podcast.webp', '04-Portrait.wav']


def context():
    return f"{REPO}/{os.environ['GITHUB_SHA']}/{os.environ['GITHUB_RUN_ID']}".encode()


def box(secret, peer, label):
    shared = secret.exchange(X25519PublicKey.from_public_bytes(bytes.fromhex(peer)))
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=context(),
               info=b'adpilot/ro-pairs/v1/' + label).derive(shared)
    return AESGCM(key)


def seal(key, data):
    nonce = os.urandom(12)
    return nonce + key.encrypt(nonce, data, context())


def unseal(key, data):
    return key.decrypt(data[:12], data[12:], context())


def init(root):
    secret = X25519PrivateKey.generate()
    with (root / 'session').open('xb') as f:
        f.write(secret.private_bytes_raw())
    channel = secret.public_key().public_bytes_raw().hex()
    (root / 'receiver.pub').write_text(channel)
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as f:
        f.write(f'channel={channel}\n')


def api(path):
    import requests
    r = requests.get(f'https://api.github.com/repos/{REPO}/git/{path}', timeout=20,
                     headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN']},
                     allow_redirects=False)
    if r.status_code != 200:
        raise ValueError('GitHub API unavailable')
    return r.json()


def receive(root):
    import requests
    run=os.environ["GITHUB_RUN_ID"]
    if not run.isdigit():
        raise ValueError
    address=f"https://adpilot-staging-ro-{run}.daniel-dobos.workers.dev/input"
    until=time.monotonic()+1200
    while time.monotonic() < until:
        try:
            r=requests.get(address,headers={"Authorization":(root/"poll").read_text()},
                           timeout=12,allow_redirects=False)
            if r.status_code==200:
                data=r.content
                break
        except requests.RequestException:
            pass
        time.sleep(4)
    else:
        raise TimeoutError
    secret = X25519PrivateKey.from_private_bytes((root / 'session').read_bytes())
    clear = unseal(box(secret, RECEIVER, b'inputs'), bytes(data))
    folder = root / 'inputs'
    folder.mkdir()
    with zipfile.ZipFile(io.BytesIO(clear)) as z:
        if sorted(z.namelist()) != sorted(NAMES) or sum(f.file_size for f in z.infolist()) > 1200000:
            raise ValueError
        for name in NAMES:
            (folder / name).write_bytes(z.read(name))
    if api('ref/heads/' + BRANCH)['object']['sha'] != os.environ['GITHUB_SHA']:
        raise ValueError


def collect(root):
    secret = X25519PrivateKey.from_private_bytes((root / 'session').read_bytes())
    outputs = root / 'outputs'
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for path in sorted(outputs.iterdir()):
            if path.name == 'status.json' or re.fullmatch('0[1-5]-(standard|premium)[.]mp4', path.name):
                archive.write(path, path.name)
    (root / 'results.bin').write_bytes(seal(box(secret, RECEIVER, b'results'), data.getvalue()))


def render(root):
    from scripts.ro_pairs import run
    key = os.environ.pop('STAGING_WAVESPEED_API_KEY')
    if not key:
        raise ValueError
    outputs = root / 'outputs'
    outputs.mkdir()
    from scripts.ro_pairs import _inputs, _balance
    from scripts.ro_history import BATCH
    from scripts.ro_probe import upload
    from adpilot.providers.video_router import WaveSpeedProvider
    from decimal import Decimal
    import hashlib
    import json
    report={'step':'validation'}
    try:
        audio, pictures = _inputs(root / 'inputs')
        if hashlib.sha256(b''.join(pictures + [audio])).hexdigest() != BATCH:
            raise ValueError
        report['step']='funds'
        ready = json.loads((root/'probe.json').read_text())
        provider = WaveSpeedProvider()
        threshold = Decimal(ready['required_usd'])
        if (ready['step']!='ready' or not 0<threshold<=Decimal('4.95')
                or _balance(provider, key)<threshold):
            raise ValueError
        urls=[]
        for i,picture in enumerate(pictures):
            report['step']='webp_'+str(i+1)
            urls.append(upload(provider,picture,'image/webp',key,report))
        report['step']='audio'
        urls.append(upload(provider,audio,'audio/wav',key,report))
        if len(set(urls))!=6:
            raise ValueError
        report['step']='quote'
        run(root / 'inputs', outputs, key, matched=urls)
    except Exception as exc:
        status=outputs/'status.json'
        if not status.exists() or not status.stat().st_size:
            report.update(failure=type(exc).__name__)
            status.write_text(json.dumps(report))
        raise
    if len(list(outputs.glob('*.mp4'))) != 10:
        raise ValueError


if __name__ == '__main__':
    os.umask(0o077)
    if (os.getenv('GITHUB_REPOSITORY') != REPO or os.getenv('GITHUB_REF') != 'refs/heads/' + BRANCH
            or os.getenv('GITHUB_RUN_ATTEMPT') != '1' or os.getenv('GITHUB_EVENT_NAME') != 'push'):
        sys.exit('Outside approved run')
    root = Path(os.environ['RUNNER_TEMP']) / 'paired'
    root.mkdir(exist_ok=True)
    ops = {'init': init, 'receive': receive, 'render': render, 'collect': collect}
    try:
        ops[sys.argv[1]](root)
    except Exception as exc:
        sys.exit(f'Phase failed ({type(exc).__name__})')
