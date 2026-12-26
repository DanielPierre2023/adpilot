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

RECEIVER = '2030fe84b48d624061e925d912ef4552536b2d8239a764daadb199d48e5fe41a'
VERIFY = '04800bf168c518504d26ff1932e3781c662adc0b3049f8d1f694c78c4a8541f02f38940c47a96881becdb0abf015fed692945f7878561346148acadeeb006a72c9'
BRANCH = 'qa/ro-basic-retest-20261226'
REPO = 'DanielPierre2023/adpilot'
NAMES = ['01-News.webp', '02-Cafe.webp', '03-Full-body.webp',
         '05-Podcast.webp', 'speech.wav']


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
    until=time.monotonic()+2220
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
        if sorted(z.namelist()) != sorted(NAMES + ['review']) or sum(f.file_size for f in z.infolist()) > 1200000:
            raise ValueError
        for name in NAMES + ["review"]:
            (folder / name).write_bytes(z.read(name))
    from scripts.ro_fresh import verify
    verify(root, (folder/'review').read_text())
    if api('ref/heads/' + BRANCH)['object']['sha'] != os.environ['GITHUB_SHA']:
        raise ValueError


def collect(root):
    secret = X25519PrivateKey.from_private_bytes((root / 'session').read_bytes())
    outputs = root / 'outputs'
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for path in sorted(outputs.iterdir()):
            if path.name in ('status.json','speech.wav','take.json') or re.fullmatch('0[1235]-economy[.]mp4', path.name):
                archive.write(path, path.name)
    (root / 'results.bin').write_bytes(seal(box(secret, RECEIVER, b'results'), data.getvalue()))


def render(root):
    from scripts import ro_fresh
    ro_fresh.render(root,os.environ.pop("STAGING_WAVESPEED_API_KEY"))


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
