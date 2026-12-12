"""Fixtures shared by the network-connector tests (imported by those test modules)."""
from __future__ import annotations

import pytest

from adpilot.publish.networks import _common
from networks_fake import MP4, PNG, FakeNet

ORIGIN = "https://app.example.com"
CREDS = {
    "LINKEDIN_CLIENT_ID": "li-id", "LINKEDIN_CLIENT_SECRET": "li-secret",
    "TIKTOK_CLIENT_KEY": "tt-key", "TIKTOK_CLIENT_SECRET": "tt-secret",
    "X_CLIENT_ID": "x-id", "X_CLIENT_SECRET": "x-secret",
    "PINTEREST_APP_ID": "pin-id", "PINTEREST_APP_SECRET": "pin-secret",
    "GOOGLE_OAUTH_CLIENT_ID": "g-id", "GOOGLE_OAUTH_CLIENT_SECRET": "g-secret",
    "THREADS_APP_ID": "th-id", "THREADS_APP_SECRET": "th-secret",
    "REDDIT_CLIENT_ID": "rd-id", "REDDIT_CLIENT_SECRET": "rd-secret", "REDDIT_API_APPROVED": "1",
    "SNAPCHAT_CLIENT_ID": "sc-id", "SNAPCHAT_CLIENT_SECRET": "sc-secret", "SNAPCHAT_PUBLIC_PROFILE_APPROVED": "1",
}


@pytest.fixture()
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", ORIGIN)
    for k, v in CREDS.items():
        monkeypatch.setenv(k, v)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.publish import connections

    connections.invalidate()
    yield tmp_path


@pytest.fixture()
def fake(env, monkeypatch):
    f = FakeNet()
    _common.set_transport(f.transport())
    slept = []
    monkeypatch.setattr(_common, "_sleep", lambda s: slept.append(s))
    f.slept = slept
    _common.reset_windows()
    yield f
    _common.set_transport(None)


def own_media(kind: str = "image", account: str = "acme") -> str:
    """An absolute, signed AdPilot media URL for fresh bytes owned by ``account``."""
    from adpilot import gallery, media_urls

    if kind == "image":
        mid, _ = gallery.save(PNG, account_id=account)
    else:
        mid, _ = gallery.save_video(MP4, account_id=account)
    return media_urls.absolute(media_urls.sign(mid, kind, ttl=3600))
