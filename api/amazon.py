"""Eero API."""

import base64
import hashlib
from http import HTTPMethod
import secrets
from typing import Any
import urllib.parse

from .const import API_ENDPOINT, URL_ACCOUNT
from .exception import EeroException


def generate_amazon_oauth_url(self) -> dict[str, str]:
    """Generate Amazon OpenID + OAuth2 PKCE (S256) login URL for eero."""
    verifier = (
        base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    )
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    state = (
        base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    )

    device_type = "A2W01JEFAJFTXI"
    serial = secrets.token_hex(16).upper()
    client_hex = f"{serial}#{device_type}".encode().hex()

    self._amazon_pkce_state = {
        "code_verifier": verifier,
        "code_challenge": challenge,
        "state": state,
        "client_id": client_hex,
    }

    return_to = f"https://www.amazon.com/ap/maplanding?state={state}"
    params = {
        "openid.assoc_handle": "amzn_eero_mobile_android_us",
        "pageId": "eero_mobile_accounts",
        "language": "en_US",
        "openid.ns": "http://specs.openid.net/auth/2.0",
        "openid.mode": "checkid_setup",
        "openid.claimed_id": "http://specs.openid.net/auth/2.0/identifier_select",
        "openid.identity": "http://specs.openid.net/auth/2.0/identifier_select",
        "openid.ns.pape": "http://specs.openid.net/extensions/pape/1.0",
        "openid.pape.max_auth_age": "0",
        "openid.ns.oa2": "http://www.amazon.com/ap/ext/oauth/2",
        "openid.oa2.response_type": "code",
        "openid.oa2.scope": "device_auth_access",
        "openid.oa2.client_id": f"device:{client_hex}",
        "openid.oa2.code_challenge": challenge,
        "openid.oa2.code_challenge_method": "S256",
        "openid.return_to": return_to,
        "accountStatusPolicy": "P1",
    }
    login_url = f"https://www.amazon.com/ap/signin?{urllib.parse.urlencode(params)}"
    return {
        "login_url": login_url,
        "state": state,
        "code_challenge": challenge,
    }


def login_amazon_exchange(self, code_or_url: str) -> dict[str, Any]:
    """Exchange Amazon OAuth2 callback URL, auth code, access token, or user_token for an eero account."""
    raw = str(code_or_url or "").strip()
    if not raw:
        raise EeroException(
            error="amazon_login_failed",
            message="Authorization code, callback URL, or token is required",
        )

    extracted_code = ""
    extracted_access_token = ""
    returned_state = ""

    if (
        raw.startswith(("http://", "https://"))
        or "?" in raw
        or "openid.oa2.authorization_code=" in raw
        or "code=" in raw
        or "access_token=" in raw
    ):
        parsed = urllib.parse.urlparse(raw)
        qs = urllib.parse.parse_qs(parsed.query or parsed.fragment or raw.lstrip("?"))
        if qs.get("error") or qs.get("openid.error"):
            raise EeroException(
                error="amazon_login_failed",
                message="Amazon returned an OAuth error in callback URL",
                payload=raw[:200],
            )
        if qs.get("state"):
            returned_state = qs["state"][0]
        if qs.get("openid.oa2.authorization_code"):
            extracted_code = qs["openid.oa2.authorization_code"][0]
        elif qs.get("code"):
            extracted_code = qs["code"][0]
        if qs.get("access_token"):
            extracted_access_token = qs["access_token"][0]
        if qs.get("user_token"):
            raw = qs["user_token"][0]
    elif raw.startswith(("Atza|", "Atna|")):
        extracted_access_token = raw
    elif len(raw) < 40 or not any(ch in raw for ch in ("|", "/")):
        extracted_code = raw

    pkce_state = self._amazon_pkce_state or {}
    if (
        returned_state
        and pkce_state.get("state")
        and returned_state != pkce_state.get("state")
    ):
        raise EeroException(
            error="amazon_login_failed",
            message="Amazon OAuth state mismatch — use the callback URL from the current Sign-In link",
        )

    verifier = pkce_state.get("code_verifier") or ""
    client_hex = pkce_state.get("client_id") or ""

    if extracted_code and not extracted_access_token:
        if not verifier or not client_hex:
            raise EeroException(
                error="amazon_login_failed",
                message="Missing PKCE verifier state for authorization code exchange",
            )
        token_resp = self.timeout(
            lambda: self.session.post(
                "https://api.amazon.com/auth/token",
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "x-amzn-identity-auth-domain": "api.amazon.com",
                },
                json={
                    "app_name": "eero",
                    "app_version": "1.1.0",
                    "source_token_type": "authorization_code",
                    "source_token": extracted_code,
                    "requested_token_type": "access_token",
                    "code_verifier": verifier,
                    "code_algorithm": "SHA-256",
                    "client_id": client_hex,
                    "client_domain": "DeviceLegacy",
                },
                timeout=30,
            )
        )
        if not token_resp.ok:
            raise EeroException(
                code=token_resp.status_code,
                error="amazon_login_failed",
                message="Amazon /auth/token exchange failed",
                payload=token_resp.text,
            )
        token_data = self.decode_json(token_resp)
        extracted_access_token = str(token_data.get("access_token") or "")

    user_token: str | None = None
    if extracted_access_token:
        eero_resp = self.timeout(
            lambda: self.session.post(
                f"{API_ENDPOINT}/2.2/login/amazon",
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "User-Agent": "eero-ios/3.47.0",
                },
                json={
                    "auth_token": extracted_access_token,
                    "create_account": False,
                },
                timeout=30,
            )
        )
        if not eero_resp.ok:
            raise EeroException(
                code=eero_resp.status_code,
                error="amazon_login_failed",
                message="eero /2.2/login/amazon exchange failed",
                payload=eero_resp.text,
            )
        eero_data = self.decode_json(eero_resp).get("data") or {}
        user_token = eero_resp.cookies.get("s") or eero_data.get("user_token")

    if not user_token and len(raw) >= 16 and not raw.startswith("http"):
        user_token = raw

    if not user_token:
        raise EeroException(
            error="amazon_login_failed",
            message="Could not obtain an eero session token from Amazon callback or token",
        )

    prev_token = self.user_token
    try:
        self.user_token = user_token
        account = self.call(method=HTTPMethod.GET, url=URL_ACCOUNT)
    except Exception:
        self.user_token = prev_token
        raise

    if not account:
        self.user_token = prev_token
        raise EeroException(
            error="amazon_login_failed",
            message="eero /2.2/account returned empty data after Amazon login",
        )
    return account
