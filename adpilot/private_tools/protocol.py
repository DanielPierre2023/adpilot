"""Shared wire format. TLS enrollment pins a separate verification key per session."""

import base64
import hashlib
import json
import os
import time
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes

APPS = {"voice": "chatterbox-turbo-en", "desktop": "adpilot-private-pad"}


def encode(data):
    return base64.b64encode(data).decode("ascii")


def decode(text):
    return base64.b64decode(text, validate=True)


def canonical(body):
    return json.dumps(
        body, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def cipher(token, job):
    key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=job.encode(),
        info=b"adpilot-private-reference-v1",
    ).derive(token.encode())
    return AESGCM(key)


def wrap(token, job, raw):
    nonce = os.urandom(12)
    return encode(nonce + cipher(token, job).encrypt(nonce, raw, job.encode()))


def unwrap(token, job, data):
    payload = decode(data)
    return cipher(token, job).decrypt(payload[:12], payload[12:], job.encode())


def verify(session, packet, phase):
    task = packet["task"]
    Ed25519PublicKey.from_public_bytes(decode(session["public"])).verify(
        decode(packet["signature"]), canonical(task)
    )
    if (
        task["phase"] != phase
        or task["app"] != APPS[session["kind"]]
        or any(task[k] != session[k] for k in ("account", "device", "kind"))
    ):
        raise ValueError("wrong task scope")
    if task["expires"] <= time.time() or task["expires"] > session["expires"]:
        raise ValueError("expired task")
    return task
