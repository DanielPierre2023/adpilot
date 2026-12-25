"""One-use, private staging comparison. Only sealed data leaves this runner via CI."""
import base64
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
import requests

RECEIVER = '222d6e1f0dd9572c3907c8ea0b948792c706b8af8961e7852a6c44c20c69dc5b'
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
    r = requests.get(f'https://api.github.com/repos/{REPO}/git/{path}', timeout=20,
                     headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN']},
                     allow_redirects=False)
    if r.status_code != 200:
        raise ValueError('GitHub API unavailable')
    return r.json()


def receive(root):
    prefix = f"heads/qa/ro-input-{os.environ['GITHUB_RUN_ID']}-"
    until = time.monotonic() + 1100
    while time.monotonic() < until:
        refs = api('matching-refs/' + prefix)
        if refs:
            break
        time.sleep(12)
    else:
        raise TimeoutError
    if len(refs) != 1 or refs[0]['object']['sha'] != os.environ['GITHUB_SHA']:
        raise ValueError
    tree = refs[0]['ref'].removeprefix('refs/' + prefix)
    if not re.fullmatch('[a-f0-9]{40}', tree):
        raise ValueError
    listing = api('trees/' + tree)
    parts = listing['tree']
    if listing['truncated'] or not 1 <= len(parts) <= 32:
        raise ValueError
    data = bytearray()
    for i, p in enumerate(parts):
        if p['type'] != 'blob' or p['path'] != f'{i:02}' or not 1 <= p['size'] <= 128000:
            raise ValueError
        data.extend(base64.b64decode(api('blobs/' + p['sha'])['content']))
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
    run(root / 'inputs', outputs, key)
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
