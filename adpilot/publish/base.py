"""The social-network connector contract and registry.

Every network AdPilot connects to and posts on implements :class:`NetworkConnector`
and registers ONE instance::

    from adpilot.publish.base import NetworkConnector, register

    class LinkedInConnector(NetworkConnector):
        name = "linkedin"                     # URL segment + connection key
        display = "LinkedIn"
        scopes = ("w_member_social",)
        supports = {"organic_image": True, ...}
        uses_pkce = True
        def auth_url(self, state, redirect_uri, code_challenge=None): ...
        def exchange_code(self, code, redirect_uri, code_verifier=None) -> TokenSet: ...
        def list_targets(self, token) -> list[Target]: ...
        def publish(self, target, token, payload) -> PublishResult: ...

    register(LinkedInConnector())

That is all a network needs to get the generic OAuth routes
(adpilot/api/routes_connect.py):

* ``GET /connect/{network}/start`` (account owner) -> ``{"url": ...}``. The state is
  minted by publish/oauth_state.py: HMAC-signed, bound to network + account + user,
  single-use, 10-minute TTL, with a PKCE S256 challenge when ``uses_pkce``.
* ``GET /connect/{network}/callback`` (account owner) consumes the state (a state
  from another user, account or network is rejected), calls ``exchange_code`` with the
  stored verifier, then ``connect(account_id, tokens)`` which stores the connection
  (tokens sealed at rest by publish/connections.py), and redirects to
  ``/app?connect=<network>&status=connected|denied|badstate|error``.

Rules for implementations:

* All HTTP goes to the network's own fixed API hosts (never to a user-supplied URL;
  if a payload carries a media URL the NETWORK fetches it, AdPilot does not).
* Never log tokens or put them in URLs we build for the browser; tokens travel in
  POST bodies / headers to the network only.
* ``publish`` returns a :class:`PublishResult` and raises only for transport errors;
  a refused post is ``ok=False`` with ``error``.
* ``supports`` keys: organic_image, organic_video, carousel, story, reel, paid.
* A network whose API is partner-gated (the network must approve the platform app
  first: Snapchat's Public Profile API, Reddit's Data API) sets ``approval_env``. Until
  the owner sets that env flag to ``1``, ``availability()`` is ``approval_required``:
  ``describe()`` says so (with ``availability_note``) and the connect route refuses,
  instead of offering a sign-in that cannot work.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Optional

SUPPORT_KEYS = ("organic_image", "organic_video", "carousel", "story", "reel", "paid")


class ConnectorError(RuntimeError):
    """A network call failed (message is safe to show; never contains a token)."""


class NotSupported(ConnectorError):
    """The network or this connector does not offer the operation."""


@dataclass
class TokenSet:
    access_token: str
    refresh_token: Optional[str] = None
    expires_at: Optional[float] = None          # epoch seconds
    scopes: tuple = ()
    extra: dict = field(default_factory=dict)

    def __repr__(self) -> str:                  # never print a token
        return f"TokenSet(expires_at={self.expires_at!r}, scopes={self.scopes!r})"


@dataclass
class Target:
    """Where a post goes: a Page, an Instagram account, an organisation, a profile."""
    id: str
    name: str = ""
    kind: str = ""
    token: Optional[str] = None                 # a per-target token (e.g. a Page token)
    extra: dict = field(default_factory=dict)

    def __repr__(self) -> str:
        return f"Target(id={self.id!r}, name={self.name!r}, kind={self.kind!r})"


@dataclass
class PostPayload:
    caption: str = ""
    link: Optional[str] = None
    image_url: Optional[str] = None             # a public URL the network downloads
    video_url: Optional[str] = None
    media_urls: list = field(default_factory=list)   # carousel
    format: str = "post"                        # post | story | reel | carousel
    scheduled_unix: Optional[int] = None
    extra: dict = field(default_factory=dict)
    # the media was made or composited with generative AI: connectors set the network's
    # AI label from it (adpilot/shield/flags.py: ai_fields(network) / apply(payload, network))
    ai_generated: bool = False


@dataclass
class PublishResult:
    ok: bool
    remote_id: Optional[str] = None
    permalink: Optional[str] = None
    scheduled: bool = False
    error: Optional[str] = None
    raw: dict = field(default_factory=dict)

    def to_dict(self, platform: str = "") -> dict:
        d = asdict(self)
        if platform:
            d["platform"] = platform
        return d


class NetworkConnector(ABC):
    name: str = ""
    display: str = ""
    scopes: tuple = ()
    supports: dict = {}
    uses_pkce: bool = False
    # UI metadata (served by describe() and GET /publish/specs; chips and badges use it)
    short_label: str = ""                 # 2-3 letter badge, e.g. "FB", "IG", "LI"
    glyph: str = ""                       # 1-2 characters for an icon badge
    brand_color: str = "#334155"
    # partner-gated APIs (see the module doc)
    approval_env: str = ""                # env flag set to 1 once the network approved the app
    approval_note: str = ""               # shown while approval is missing (safe, no secrets)

    # -- configuration --------------------------------------------------- #
    def is_configured(self) -> bool:
        """True when the platform app credentials for this network are set."""
        return True

    def is_approved(self) -> bool:
        """False while a partner-gated network has not approved the platform app."""
        import os

        if not self.approval_env:
            return True
        return (os.environ.get(self.approval_env) or "").strip().lower() in ("1", "true", "yes", "on")

    def availability(self) -> str:
        """``available``, ``unconfigured`` (no app credentials) or ``approval_required``."""
        if not self.is_configured():
            return "unconfigured"
        return "available" if self.is_approved() else "approval_required"

    def media_requirements(self) -> dict:
        """Per format limits, e.g. ``{"image": {"max_bytes": ..., "aspects": [...]}}``."""
        return {}

    # -- OAuth ----------------------------------------------------------- #
    @abstractmethod
    def auth_url(self, state: str, redirect_uri: str, code_challenge: Optional[str] = None) -> str:
        """The network's consent URL the browser opens."""

    @abstractmethod
    def exchange_code(self, code: str, redirect_uri: str, code_verifier: Optional[str] = None) -> TokenSet:
        """Trade the authorization code for tokens (server to server)."""

    def refresh(self, token: TokenSet) -> TokenSet:
        raise NotSupported(f"{self.name} tokens cannot be refreshed")

    @abstractmethod
    def list_targets(self, token: TokenSet) -> list[Target]:
        """Pages / accounts / organisations the user may post as."""

    def connect(self, account_id: Optional[str], token: TokenSet) -> dict:
        """Store the connection for ``account_id`` (default: the first target).
        Returns a short summary safe to show (no tokens)."""
        from . import connections

        targets = self.list_targets(token)
        if not targets:
            raise ConnectorError(f"no {self.display or self.name} accounts found to post as")
        t = targets[0]
        connections.save_connection({"platform": self.name, "token": t.token or token.access_token,
                                     "refresh_token": token.refresh_token, "target": t.id,
                                     "name": t.name}, account_id)
        return {self.name: {"target": t.id, "name": t.name}, "targets": len(targets)}

    # -- posting --------------------------------------------------------- #
    @abstractmethod
    def publish(self, target: Target, token: str, payload: PostPayload) -> PublishResult:
        """Post (or schedule natively) ``payload`` as ``target``."""

    def delete(self, target: Target, token: str, remote_id: str) -> bool:
        raise NotSupported(f"{self.name} does not support deleting posts")

    def describe(self) -> dict:
        """Public description for the UI (no secrets)."""
        sup = {k: bool((self.supports or {}).get(k)) for k in SUPPORT_KEYS}
        avail = self.availability()
        return {"name": self.name, "display": self.display or self.name, "supports": sup,
                "configured": bool(self.is_configured()), "pkce": bool(self.uses_pkce),
                "availability": avail,
                "availability_note": self.approval_note if avail == "approval_required" else "",
                **ui_meta(self)}


def ui_meta(c: "NetworkConnector") -> dict:
    """Label, short label, glyph and colour of a network, for chips and badges."""
    label = c.display or c.name
    short = (c.short_label or "").strip() or label[:2].upper()
    return {"label": label, "short": short[:4], "glyph": (c.glyph or short[:1])[:2],
            "brand_color": c.brand_color or "#334155"}


def network_labels() -> dict:
    """``{network: {label, short, glyph, brand_color}}`` for every registered connector."""
    return {c.name: ui_meta(c) for c in all_connectors()}


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #
_REGISTRY: dict[str, NetworkConnector] = {}


def register(connector: NetworkConnector) -> NetworkConnector:
    import re

    if not isinstance(connector, NetworkConnector):
        raise TypeError("register() takes a NetworkConnector instance")
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", connector.name or ""):
        raise ValueError(f"bad connector name {connector.name!r}")
    _REGISTRY[connector.name] = connector
    return connector


def get(name: str) -> Optional[NetworkConnector]:
    _load_builtin()
    return _REGISTRY.get((name or "").strip().lower())


def all_connectors() -> list[NetworkConnector]:
    _load_builtin()
    return [_REGISTRY[k] for k in sorted(_REGISTRY)]


_loaded = False


def _load_builtin() -> None:
    global _loaded
    if _loaded:
        return
    _loaded = True
    from . import meta  # noqa: F401  (registers the Meta connector)
    from . import networks  # noqa: F401  (LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google Business,
    #                                     Reddit, Snapchat)
