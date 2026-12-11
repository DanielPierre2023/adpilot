"""Google sign-in shared by the YouTube and Google Business Profile connectors.

OAuth 2.0 for web server apps with PKCE: consent at
``https://accounts.google.com/o/oauth2/v2/auth`` (``access_type=offline`` and
``prompt=consent`` so a refresh token is always issued), token at
``https://oauth2.googleapis.com/token``. Access tokens last one hour; the refresh token
does not rotate. One Google Cloud OAuth client (``GOOGLE_OAUTH_CLIENT_ID`` /
``GOOGLE_OAUTH_CLIENT_SECRET``) serves both networks; each requests only its own scopes.
"""
from __future__ import annotations

from ._common import NetworkError, OAuth2Connector, json_of

_GOOGLE_REASONS = {
    "quotaExceeded": ("rate", "the daily Google API quota is used up; the post will be retried tomorrow"),
    "rateLimitExceeded": ("rate", "Google rate limit reached; the post will be retried shortly"),
    "userRateLimitExceeded": ("rate", "Google rate limit reached; the post will be retried shortly"),
    "uploadLimitExceeded": ("rate", "this YouTube channel reached its daily upload limit"),
    "youtubeSignupRequired": ("permission", "this Google account has no YouTube channel yet"),
    "forbidden": ("permission", "Google refused: the connected account lacks permission"),
    "authError": ("auth", "Google connection expired or was revoked; reconnect"),
}


class GoogleConnector(OAuth2Connector):
    uses_pkce = True
    authorize_endpoint = "https://accounts.google.com/o/oauth2/v2/auth"
    token_endpoint = "https://oauth2.googleapis.com/token"
    client_id_env = "GOOGLE_OAUTH_CLIENT_ID"
    client_secret_env = "GOOGLE_OAUTH_CLIENT_SECRET"
    extra_auth_params = {"access_type": "offline", "prompt": "consent", "include_granted_scopes": "true"}
    refresh_margin_s = 5 * 60

    def _auth(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def _check(self, resp, ok=(200, 201, 204)) -> dict:
        if resp.status_code in ok:
            return json_of(resp)
        err = json_of(resp).get("error") or {}
        if not isinstance(err, dict):
            err = {"message": str(err)}
        reasons = [e.get("reason") for e in (err.get("errors") or []) if isinstance(e, dict)]
        details = err.get("details") or []
        for d in details if isinstance(details, list) else []:
            if isinstance(d, dict) and d.get("reason"):
                reasons.append(d["reason"])
        code = next((r for r in reasons if r in _GOOGLE_REASONS), "")
        raise self.fail(resp, _GOOGLE_REASONS, code=code, detail=err.get("message"))

    def refresh(self, token):
        try:
            return super().refresh(token)
        except NetworkError as e:
            if e.code == "invalid_grant":
                e.kind = "auth"
            raise
