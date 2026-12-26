"""Public API: per-account API keys, the REST API under ``/api/v1`` and the MCP server
at ``/mcp`` (Streamable HTTP, official MCP Python SDK).

| Route | Guard |
| --- | --- |
| GET /account/api-keys | perm keys.manage |
| POST /account/api-keys (key shown once) | perm keys.manage |
| DELETE /account/api-keys/{kid} | perm keys.manage |
| GET /api/v1/brands | API key, scope read |
| POST /api/v1/campaign-kits | API key, scope generate |
| GET /api/v1/jobs/{id} | API key, scope read |
| GET /api/v1/creatives | API key, scope read |
| POST /api/v1/approvals | API key, scope approvals |
| POST /api/v1/posts | API key, scope publish |
| POST /mcp | API key (tools check the same scopes) |

Keys travel only in the ``Authorization: Bearer`` header (never in URLs). Every key
call is rate limited per key (120/min) and failed attempts per client IP.
"""
from __future__ import annotations

import contextvars
import functools
import json
from typing import Any, Optional

from fastapi import Body, Depends, HTTPException, Request
from starlette.routing import Route

from .. import apikeys
from . import agency_api as svc
from .deps import _mark, current_account_id, new_router, register_public_path, require_perm

router = new_router(tags=["api"])
register_public_path("/api/v1/")
register_public_path("/mcp")

KEY_RATE = 120          # calls per key per minute
FAIL_RATE = 20          # failed key attempts per IP per minute


def _ip(headers, client) -> str:
    from ..request_ctx import client_ip

    return client_ip(headers, client[0] if client else None)


def _authenticate(authorization: str, ip: str) -> dict:
    """The principal for a bearer key, or HTTPException(401/429)."""
    from .. import ratelimit

    raw = apikeys.bearer(authorization)
    p = apikeys.verify(raw) if raw else None
    if not p:
        if not ratelimit.allow(f"apikey-fail:{ip}", FAIL_RATE):
            raise HTTPException(429, "too many failed attempts — try again in a minute")
        raise HTTPException(401, "a valid API key is required (Authorization: Bearer adp_...)",
                            headers={"WWW-Authenticate": "Bearer"})
    if not ratelimit.allow(f"apikey:{p['key_id']}", KEY_RATE):
        raise HTTPException(429, "rate limit: 120 requests per minute per key", headers={"Retry-After": "60"})
    return p


def api_key(request: Request) -> dict:
    return _authenticate(request.headers.get("authorization") or "", _ip(request.headers, request.client))


_mark(api_key)


def _call(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except svc.ApiError as e:
        raise HTTPException(e.status_code, e.detail) from None


# -- key management (studio session) ----------------------------------------- #
@router.get("/account/api-keys")
def keys_list(user=Depends(require_perm("keys.manage")), aid=Depends(current_account_id)):
    from .tool_control import guarded, enabled

    return {"enabled": apikeys.enabled(aid), "scopes": list(apikeys.SCOPES), "keys": apikeys.list_keys(aid),
            "control": guarded(aid) and user.get("role") == "owner", "catalog": enabled("TOOL_CATALOG", aid)}


@router.post("/account/api-keys")
def keys_create(body: dict = Body(...), user=Depends(require_perm("keys.manage")), aid=Depends(current_account_id)):
    b = body or {}
    try:
        out = apikeys.create(aid, user, str(b.get("name") or ""), b.get("scopes") or [], b.get("ttl_days"))
    except apikeys.ApiKeyError as e:
        raise HTTPException(e.status_code, e.detail) from None
    from fastapi.responses import JSONResponse

    return JSONResponse(out, headers={"Cache-Control": "no-store"})


@router.delete("/account/api-keys/{kid}")
def keys_revoke(kid: str, user=Depends(require_perm("keys.manage")), aid=Depends(current_account_id)):
    if not apikeys.revoke(aid, kid, user):
        raise HTTPException(404, "unknown key")
    return {"revoked": kid}


# -- REST ---------------------------------------------------------------------- #
@router.get("/api/v1/brands")
def api_brands(p=Depends(api_key)):
    return {"brands": _call(svc.list_brands, p)}


@router.post("/api/v1/campaign-kits", status_code=202)
def api_campaign_kit(body: dict = Body(...), p=Depends(api_key)):
    b = body or {}
    return _call(svc.create_campaign_kit, p, str(b.get("brand") or ""), b.get("objective") or "traffic",
                 b.get("n_variants") or 2, b.get("platforms"), b.get("language"), b.get("focus"),
                 b.get("landing_url"))


@router.get("/api/v1/jobs/{job_id}")
def api_job(job_id: str, p=Depends(api_key)):
    return _call(svc.get_job, p, job_id)


@router.get("/api/v1/localizations")
def api_localizations(brand: str, p=Depends(api_key)):
    return {"versions": _call(svc.list_localizations, p, brand)}


@router.get("/api/v1/creatives")
def api_creatives(brand: Optional[str] = None, limit: int = 12, p=Depends(api_key)):
    return {"creatives": _call(svc.list_creatives, p, brand, limit)}


@router.post("/api/v1/approvals")
def api_approval(body: dict = Body(...), p=Depends(api_key)):
    b = body or {}
    return _call(svc.request_approval, p, str(b.get("brand") or ""), b.get("items") or [],
                 str(b.get("title") or ""), str(b.get("note") or ""), bool(b.get("review_link", True)),
                 b.get("ttl_hours") or 168)


@router.post("/api/v1/posts")
def api_post(body: dict = Body(...), p=Depends(api_key)):
    b = body or {}
    return _call(svc.schedule_post, p, str(b.get("brand") or ""), str(b.get("caption") or ""),
                 str(b.get("platform") or "meta"), b.get("link"), b.get("image"), b.get("scheduled_for"))


# --------------------------------------------------------------------------- #
# MCP server (Streamable HTTP, stateless, JSON responses)
# --------------------------------------------------------------------------- #
_PRINCIPAL: contextvars.ContextVar[Optional[dict]] = contextvars.ContextVar("adpilot_mcp_principal", default=None)
_SERVER = None


async def _run(fn, *a, **kw) -> Any:
    import anyio
    from mcp.server.mcpserver.exceptions import ToolError

    p = _PRINCIPAL.get()
    if not p:
        raise ToolError("not authenticated")
    try:
        return await anyio.to_thread.run_sync(functools.partial(fn, p, *a, **kw))
    except svc.ApiError as e:       # a safe, user-facing message (shown as the tool error)
        raise ToolError(f"{e.detail} ({e.status_code})") from None


def mcp_server():
    """The MCP server with AdPilot's tools (built once)."""
    global _SERVER
    if _SERVER is not None:
        return _SERVER
    from mcp.server import MCPServer

    srv = MCPServer(name="AdPilot", instructions=(
        "AdPilot: an AI advertising studio. Tools act inside the API key's account and scopes: "
        "list brands, generate campaign kits (async jobs), list creatives, request client approval, "
        "schedule organic posts."))

    @srv.tool(description="List the brands this API key can use.")
    async def list_brands() -> dict:
        return {"brands": await _run(svc.list_brands)}

    @srv.tool(description="Generate a campaign kit (ad copy + images) for a brand. Returns a job; poll get_job.")
    async def create_campaign_kit(brand: str, objective: str = "traffic", n_variants: int = 2,
                                  language: Optional[str] = None, focus: Optional[str] = None,
                                  landing_url: Optional[str] = None) -> dict:
        return await _run(svc.create_campaign_kit, brand, objective, n_variants, None, language, focus, landing_url)

    @srv.tool(description="Status and result of a job started by create_campaign_kit. Each variant carries a "
                          "machine-readable 'provenance' record (ai_generated, digitalSourceType, generator, "
                          "created) marking generated copy and pictures (EU AI Act Art. 50(2)).")
    async def get_job(job_id: str) -> dict:
        return await _run(svc.get_job, job_id)

    @srv.tool(description="List approved video language versions for a brand. Read only.")
    async def list_localizations(brand: str) -> dict:
        return {"versions": await _run(svc.list_localizations, brand)}

    @srv.tool(description="Recent generated creatives (copy + image URLs), optionally for one brand, each with "
                          "its machine-readable 'provenance' record (EU AI Act Art. 50(2)).")
    async def list_creatives(brand: Optional[str] = None, limit: int = 12) -> dict:
        return {"creatives": await _run(svc.list_creatives, brand, limit)}

    @srv.tool(description="Ask the client to approve items (kind: image|video|post|variant|creative). "
                          "Returns the approval and a signed review link.")
    async def request_approval(brand: str, items: list[dict], title: str = "", note: str = "") -> dict:
        return await _run(svc.request_approval, brand, items, title, note, True, 168)

    @srv.tool(description="Schedule an organic post (ISO 8601 scheduled_for; omit to post on the next run). "
                          "Held for approval when the client requires sign-off.")
    async def schedule_post(brand: str, caption: str, platform: str = "meta", link: Optional[str] = None,
                            image: Optional[str] = None, scheduled_for: Optional[str] = None) -> dict:
        return await _run(svc.schedule_post, brand, caption, platform, link, image, scheduled_for)

    _SERVER = srv
    return srv


async def _send_json(send, status: int, body: dict, headers: Optional[dict] = None) -> None:
    data = json.dumps(body).encode()
    hdrs = [(b"content-type", b"application/json"), (b"content-length", str(len(data)).encode()),
            (b"cache-control", b"no-store")]
    hdrs += [(k.lower().encode(), str(v).encode()) for k, v in (headers or {}).items()]
    await send({"type": "http.response.start", "status": status, "headers": hdrs})
    await send({"type": "http.response.body", "body": data})


class _McpEndpoint:
    """ASGI endpoint: authenticate the API key, then hand the request to a fresh
    stateless Streamable HTTP session manager with the principal in context."""

    async def __call__(self, scope, receive, send):
        import anyio
        from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
        from mcp.server.transport_security import TransportSecuritySettings
        from starlette.datastructures import Headers

        headers = Headers(scope=scope)
        try:
            p = await anyio.to_thread.run_sync(_authenticate, headers.get("authorization") or "",
                                               _ip(headers, scope.get("client")))
        except HTTPException as e:
            await _send_json(send, e.status_code, {"detail": e.detail}, e.headers)
            return
        token = _PRINCIPAL.set(p)
        try:
            # Host / Origin are checked by the app (CSRF origin check) and the key is a
            # bearer header, so the SDK's localhost-only DNS-rebinding guard is off.
            mgr = StreamableHTTPSessionManager(
                app=mcp_server()._lowlevel_server, json_response=True, stateless=True,
                security_settings=TransportSecuritySettings(enable_dns_rebinding_protection=False))
            async with mgr.run():
                await mgr.handle_request(scope, receive, send)
        finally:
            _PRINCIPAL.reset(token)


router.routes.append(Route("/mcp", endpoint=_McpEndpoint(), methods=["GET", "POST", "DELETE"]))
