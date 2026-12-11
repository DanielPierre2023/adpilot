"""Encryption at rest for stored secrets (BYO provider keys, social tokens, the Meta
app secret).

    seal(plaintext, aad="")  -> "v1:<kid>:<base64url(nonce || ciphertext+tag)>"
    open(token, aad="")      -> plaintext   (raises CryptoError on a bad token / key / aad)
    reveal(value, aad="")    -> plaintext for a sealed value, the value itself for legacy
                                plaintext (transparent migration on read)
    is_sealed(value)         -> bool

AES-256-GCM (``cryptography``'s AESGCM) with a fresh random 96-bit nonce per seal.
``aad`` (associated data) binds a ciphertext to where it belongs — use
``f"{account_id}:{purpose}"`` (e.g. ``"acme:byo:openai"``) so a sealed value copied
into another account or field fails to open.

Keys (env only — never the data store):
  * ``ADPILOT_ENCRYPTION_KEY``           base64 of 32 random bytes (the current key)
  * ``ADPILOT_ENCRYPTION_KEY_PREVIOUS``  optional comma-separated older keys, still
                                         accepted by open() during a rotation
Each token carries ``kid`` = first 8 hex chars of sha256(key), so open() picks the
right key and a rotation needs no flag day.

Fallbacks, with a loud warning:
  * no ADPILOT_ENCRYPTION_KEY but ADPILOT_AUTH_SECRET set: a key derived from it with
    HKDF-SHA256 (info "adpilot-at-rest-v1"). The derived key stays in the open()
    keyring even after ADPILOT_ENCRYPTION_KEY is set, so nothing becomes unreadable.
  * neither, outside production: a random dev key in ``<data_dir>/.encryption_key``
    (0600). In production with neither, seal() raises CryptoConfigError.

Generate a key:  python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"
"""
from __future__ import annotations

import base64
import hashlib
import logging
import os
import secrets as _secrets
from typing import Optional

_log = logging.getLogger("adpilot.crypto")
PREFIX = "v1:"
_ENV_KEY = "ADPILOT_ENCRYPTION_KEY"
_ENV_PREV = "ADPILOT_ENCRYPTION_KEY_PREVIOUS"
_warned: set = set()
_dev_key: Optional[bytes] = None


class CryptoError(ValueError):
    """A sealed value could not be opened (tampered, wrong key, wrong aad)."""


class CryptoConfigError(RuntimeError):
    """No usable encryption key is configured (production)."""


def _warn_once(tag: str, msg: str) -> None:
    if tag not in _warned:
        _warned.add(tag)
        _log.warning(msg)


def _b64d(s: str) -> bytes:
    s = (s or "").strip()
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)) if ("-" in s or "_" in s) \
        else base64.b64decode(s + "=" * (-len(s) % 4))


def _parse_key(raw: str) -> Optional[bytes]:
    try:
        k = _b64d(raw)
    except Exception:
        return None
    return k if len(k) == 32 else None


def _kid(key: bytes) -> str:
    return hashlib.sha256(key).hexdigest()[:8]


def _derived_from_auth_secret() -> Optional[bytes]:
    sec = (os.environ.get("ADPILOT_AUTH_SECRET") or "").strip()
    if not sec:
        return None
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                info=b"adpilot-at-rest-v1").derive(sec.encode("utf-8"))


def _dev_file_key() -> bytes:
    global _dev_key
    if _dev_key is not None:
        return _dev_key
    try:
        from .config import get_settings

        path = get_settings().data_dir / ".encryption_key"
        if path.exists():
            k = _parse_key(path.read_text(encoding="utf-8"))
            if k:
                _dev_key = k
                return k
        k = os.urandom(32)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(base64.b64encode(k).decode())
        _dev_key = k
    except Exception:
        _dev_key = os.urandom(32)   # per-process: sealed values won't survive a restart
    return _dev_key


def _reset() -> None:
    """Forget cached dev keys / warnings (tests)."""
    global _dev_key
    _dev_key = None
    _warned.clear()


def current_key() -> bytes:
    """The key seal() uses now."""
    raw = (os.environ.get(_ENV_KEY) or "").strip()
    if raw:
        k = _parse_key(raw)
        if not k:
            raise CryptoConfigError(f"{_ENV_KEY} must be base64 of exactly 32 bytes")
        return k
    d = _derived_from_auth_secret()
    if d:
        _warn_once("derived", f"{_ENV_KEY} is not set: encrypting stored secrets with a key derived "
                              "from ADPILOT_AUTH_SECRET. Set a dedicated key (see adpilot/crypto.py).")
        return d
    from .auth import is_production

    if is_production():
        raise CryptoConfigError(f"{_ENV_KEY} is not set: refusing to store secrets in production")
    _warn_once("dev", f"{_ENV_KEY} is not set: using a DEVELOPMENT key from the data dir. "
                      "Never run production like this.")
    return _dev_file_key()


def _keyring() -> dict:
    ring: dict = {}
    try:
        k = current_key()
        ring[_kid(k)] = k
    except CryptoConfigError:
        pass
    for raw in (os.environ.get(_ENV_PREV) or "").split(","):
        k = _parse_key(raw) if raw.strip() else None
        if k:
            ring.setdefault(_kid(k), k)
    d = _derived_from_auth_secret()
    if d:
        ring.setdefault(_kid(d), d)
    if _dev_key is not None:            # values sealed earlier in this dev process
        ring.setdefault(_kid(_dev_key), _dev_key)
    return ring


def is_sealed(value: object) -> bool:
    return isinstance(value, str) and value.startswith(PREFIX) and value.count(":") >= 2


def seal(plaintext: str, aad: str = "") -> str:
    """Encrypt ``plaintext`` (str). Returns a ``v1:`` token safe to store."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    if plaintext is None:
        raise ValueError("cannot seal None")
    key = current_key()
    nonce = _secrets.token_bytes(12)
    ct = AESGCM(key).encrypt(nonce, str(plaintext).encode("utf-8"), (aad or "").encode("utf-8"))
    return f"{PREFIX}{_kid(key)}:" + base64.urlsafe_b64encode(nonce + ct).decode().rstrip("=")


def open(token: str, aad: str = "") -> str:  # noqa: A001 - module-level API name by design
    """Decrypt a ``v1:`` token. Raises CryptoError if it can't be authenticated."""
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    if not is_sealed(token):
        raise CryptoError("not a sealed value")
    try:
        _, kid, body = token.split(":", 2)
        blob = _b64d(body)
    except Exception:
        raise CryptoError("malformed sealed value") from None
    key = _keyring().get(kid)
    if key is None:
        raise CryptoError("no key for this sealed value (rotated away?)")
    if len(blob) < 12 + 16:
        raise CryptoError("malformed sealed value")
    try:
        return AESGCM(key).decrypt(blob[:12], blob[12:], (aad or "").encode("utf-8")).decode("utf-8")
    except InvalidTag:
        raise CryptoError("sealed value failed authentication") from None


unseal = open


def reveal(value: object, aad: str = "") -> Optional[str]:
    """Plaintext for a stored secret: opens a sealed value, passes legacy plaintext
    through unchanged (so values written before encryption keep working until they
    are re-saved). ``None``/empty stays as is. A sealed value that fails to open
    raises CryptoError — never silently returned as ciphertext."""
    if value is None or value == "":
        return value  # type: ignore[return-value]
    if is_sealed(value):
        return open(value, aad)  # type: ignore[arg-type]
    return str(value)


def seal_if_plain(value: Optional[str], aad: str = "") -> Optional[str]:
    """Seal a plaintext value; leave an already-sealed value (or empty) unchanged."""
    if not value or is_sealed(value):
        return value
    return seal(value, aad)
