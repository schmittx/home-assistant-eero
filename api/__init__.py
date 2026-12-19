"""Eero API."""

import base64
from collections.abc import Callable
import datetime as dt
import hashlib
from http import HTTPMethod
import json
import logging
from pathlib import Path
import secrets
from typing import Any
import urllib.parse
from zoneinfo import ZoneInfo

import aiofiles
from dateutil import relativedelta
import requests

from homeassistant.util import dt as dt_util

from .account import EeroAccount
from .const import (
    ACTIVITY_MAP,
    API_ENDPOINT,
    EERO_LOGO_ICON,
    RESOURCE_MAP,
    URL_ACCOUNT,
    Activity,
    Cadence,
    Period,
)
from .util import backup_access_point_ok, premium_ok

_LOGGER = logging.getLogger(__name__)


class EeroException(Exception):
    """EeroException."""

    def __init__(
        self,
        code: int | None = None,
        error: str | None = None,
        message: str | None = None,
        payload: str | None = None,
        server_time: str | None = None,
    ) -> None:
        """Initialize."""
        super().__init__()
        self.code = code
        self.error = error
        self.message = message
        self.payload = payload
        self.server_time = server_time
        exception = self.__class__.__name__
        if self.code:
            exception = f"{exception}\n- Code: {self.code}"
        if self.error:
            exception = f"{exception}\n- Error: {self.error}"
        if self.message:
            exception = f"{exception}\n- Message: {self.message}"
        if self.payload:
            exception = f"{exception}\n- Payload: {self.payload}"
        if self.server_time:
            exception = f"{exception}\n- Server time: {self.server_time}"
        _LOGGER.error(exception)


class EeroAPI:
    """EeroAPI."""

    def __init__(
        self,
        save_location: str | None = None,
        show_eero_logo: dict[str, bool] | None = None,
        user_token: str | None = None,
    ) -> None:
        """Initialize."""
        self.data = EeroAccount(self, {})
        self.default_qr_code: bytes | None = None
        self.save_location = save_location
        self.session = requests.Session()
        self.show_eero_logo = show_eero_logo
        self.user_token = user_token
        self._amazon_pkce_state: dict[str, Any] = {}
        if self.show_eero_logo is None:
            self.show_eero_logo = {}

    @property
    def cookie(self) -> dict:
        """Cookie."""
        if self.user_token:
            return {"s": self.user_token}
        return {}

    def call(self, method: HTTPMethod, url: str, **kwargs) -> dict[str, Any] | None:
        """Call."""
        _LOGGER.debug("Calling API with method: %s and URL: %s", method, url)
        response = self.parse_response(
            lambda: self.session.request(
                method=method, url=f"{API_ENDPOINT}{url}", cookies=self.cookie, **kwargs
            )
        )
        self.save_response(response=response, name=url)
        return response

    def define_period(self, period: str, timezone: str) -> tuple:
        """Define period."""
        start, end, cadence = None, None, None
        now = dt_util.now(ZoneInfo(timezone))
        if period == Period.DAY:
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + relativedelta.relativedelta(days=1) - dt.timedelta(seconds=1)
            cadence = Cadence.HOURLY
        elif period == Period.WEEK:
            start = now - relativedelta.relativedelta(days=now.weekday() + 1)
            start = start.replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + relativedelta.relativedelta(weeks=1) - dt.timedelta(seconds=1)
            cadence = Cadence.DAILY
        elif period == Period.MONTH:
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            end = (
                start + relativedelta.relativedelta(months=1) - dt.timedelta(seconds=1)
            )
            cadence = Cadence.DAILY
        else:
            return (start, end, cadence)
        start = f"{start.astimezone(dt.UTC).replace(tzinfo=None).isoformat()}Z"
        end = f"{end.astimezone(dt.UTC).replace(tzinfo=None).isoformat()}Z"
        return (start, end, cadence)

    async def generate_default_qr_code(self) -> None:
        """Generate default QR code."""
        async with aiofiles.open(EERO_LOGO_ICON, "rb") as file:
            self.default_qr_code = await file.read()

    def get_release_notes(self, url: str) -> dict[str, Any] | None:
        """Get release notes."""
        if url:
            response = self.timeout(lambda: self.session.get(url=url))
            if not response.ok:
                raise EeroException(
                    code=response.status_code,
                    error=response.reason,
                    message=f"Unable to get release notes from URL: {url}",
                    payload=response.text,
                )
            text = self.decode_json(response)
            self.save_response(response=text, name="release_notes")
            return text
        return None

    def login(self, login: str | int) -> dict[str, Any] | None:
        """Login."""
        _LOGGER.debug("Using login: %s", login)
        response = self.call(
            method=HTTPMethod.POST,
            url="/2.2/login",
            json={"login": login},
        )
        if response:
            self.user_token = response["user_token"]
        return response

    def login_refresh(self) -> dict[str, Any] | None:
        """Login refresh."""
        _LOGGER.debug("Refreshing session")
        response = self.call(
            method=HTTPMethod.POST,
            url="/2.2/login/refresh",
        )
        if response:
            self.user_token = response["user_token"]
        return response

    def login_verify(self, code: str) -> dict[str, Any] | None:
        """Login verify."""
        _LOGGER.debug("Verifying login with code: %s", code)
        return self.call(
            method=HTTPMethod.POST,
            url="/2.2/login/verify",
            json={"code": code},
        )

    def generate_amazon_oauth_url(self) -> dict[str, str]:
        """Generate Amazon OpenID + OAuth2 PKCE (S256) login URL for eero."""
        verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
        digest = hashlib.sha256(verifier.encode("ascii")).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
        state = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")

        device_type = "A2W01JEFAJFTXI"
        serial = secrets.token_hex(16).upper()
        client_hex = f"{serial}#{device_type}".encode("utf-8").hex()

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
        if returned_state and pkce_state.get("state") and returned_state != pkce_state.get("state"):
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

    def decode_json(self, response: requests.Response) -> dict[str, Any]:
        """Decode JSON."""
        try:
            return json.loads(response.text)
        except json.decoder.JSONDecodeError as exception:
            raise EeroException(
                code=response.status_code,
                error=response.reason,
                message="Unable to decode JSON",
                payload=response.text,
            ) from exception

    def parse_response(self, function: Callable) -> dict[str, Any] | None:
        """Parse response."""
        response = self.timeout(function)
        if not response.ok:
            text = self.decode_json(response)
            meta = text.get("meta", {})
            code, error = meta.get("code"), meta.get("error")
            if all(
                [
                    code == 401,
                    any(
                        [
                            error == "error.session.invalid",
                            error == "error.session.refresh",
                        ]
                    ),
                ]
            ):
                _LOGGER.debug("Session has expired and is invalid")
                self.login_refresh()
                response = self.timeout(function)
            else:
                raise EeroException(
                    code=response.status_code,
                    error=response.reason,
                    message=f"Bad response received from URL: {response.url}",
                    payload=response.text,
                )
        text = self.decode_json(response)
        return text.get("data")

    def timeout(self, function: Callable) -> requests.Response:
        """Timeout."""
        try:
            return function()
        except requests.exceptions.Timeout as exception:
            raise EeroException(
                message="Request timed out",
            ) from exception

    def save_response(self, response: dict[str, Any] | None, name="response") -> None:
        """Save response."""
        if self.save_location and response:
            if not Path(self.save_location).is_dir():
                _LOGGER.debug("Creating directory: %s", self.save_location)
                Path(self.save_location).mkdir()
            name = name.replace("/", "_").replace(".", "_")
            file_path_name = f"{self.save_location}/{name}.json"
            _LOGGER.debug("Saving response: %s", file_path_name)
            with Path(file_path_name).open(mode="w", encoding="utf-8") as file:
                json.dump(
                    obj=response,
                    fp=file,
                    indent=4,
                    default=lambda o: "not-serializable",
                    sort_keys=True,
                )
            file.close()

    def update(
        self,
        config: dict[str, EeroUpdateConfig] | None = None,
    ) -> EeroAccount:
        """Update."""
        if config is None:
            config = {}
        try:
            account = self.call(method=HTTPMethod.GET, url=URL_ACCOUNT)
            if account:
                networks = []
                for network in account["networks"]["data"]:
                    network_url = network["url"]
                    network_id = network_url.replace("/2.2/networks/", "")
                    if config and network_id not in config:
                        continue
                    if network_data := self._update_network(
                        network_url=network_url,
                        network_config=config.get(network_id, EeroUpdateConfig()),
                        get_all=not config,
                    ):
                        networks.append(network_data)
                account["networks"]["data"] = networks
            self.save_response(response=account, name="update_data")
            self.data = EeroAccount(self, account)
        except EeroException:
            return self.data
        return self.data

    def _update_network(
        self,
        network_url: str,
        network_config: EeroUpdateConfig,
        get_all: bool,
    ) -> dict[str, Any] | None:
        """Get the data of one network."""
        network_data = self.call(method=HTTPMethod.GET, url=network_url)
        if not network_data:
            return None
        network_data["thread"] = self.call(
            method=HTTPMethod.GET,
            url=network_data["resources"]["thread"],
        )

        capabilities = network_data["capabilities"]
        if all(
            [
                get_all or network_config.get_backup_access_points,
                backup_access_point_ok(
                    capable=capabilities["backup_access_point"]["capable"],
                    requirements=capabilities["backup_access_point"]["requirements"],
                ),
                premium_ok(
                    capable=capabilities["premium"]["capable"],
                    status=network_data["premium_status"],
                ),
            ]
        ):
            backup_access_points = self.call(
                method=HTTPMethod.GET,
                url=f"{network_url}/backup_access_points",
            )
            if backup_access_points:
                network_data["backup_access_points"] = {
                    "count": len(backup_access_points),
                    "data": backup_access_points,
                }

        if get_all or network_config.get_devices:
            network_data["devices"] = self.get_resource_data(network_data, "devices")

        if get_all or network_config.get_profiles:
            network_data["profiles"] = self.get_resource_data(network_data, "profiles")

        if network_config.get_release_notes:
            network_data["updates"]["release_notes"] = self.get_release_notes(
                url=network_data["updates"]["manifest_resource"],
            )

        if network_config.activity:
            network_data["activity"] = self._update_network_activity(
                network_url=network_url,
                network_config=network_config,
                timezone=network_data["timezone"]["value"],
            )
        return network_data

    def _update_network_activity(
        self,
        network_url: str,
        network_config: EeroUpdateConfig,
        timezone: str,
    ) -> dict[str, Any]:
        """Get the activity data of one network."""
        activity_data: dict[str, Any] = {}
        for resource, activities in network_config.activity.items():
            resource = RESOURCE_MAP.get(resource, resource)
            activity_data[resource] = {}
            for activity in activities:
                if resource == "profiles":
                    activity_data[resource][activity] = {
                        profile_id: self.update_activity(
                            activity=activity,
                            network_url=network_url,
                            profile_id=profile_id,
                            resource=resource,
                            timezone=timezone,
                        )
                        for profile_id in network_config.profiles
                    }
                elif resource:
                    activity_data[resource][activity] = self.update_activity(
                        activity=activity,
                        network_url=network_url,
                        profile_id=None,
                        resource=resource,
                        timezone=timezone,
                    )
        return activity_data

    def get_resource_data(
        self,
        network_data: dict,
        resource: str,
    ) -> dict | None:
        """Get resource data."""
        resource_data = self.call(
            method=HTTPMethod.GET,
            url=network_data["resources"][resource],
        )
        return (
            {
                "count": len(resource_data),
                "data": resource_data,
            }
            if resource_data
            else None
        )

    def update_activity(
        self,
        activity: Activity,
        network_url: str,
        profile_id: int | None,
        resource: str,
        timezone: str,
    ) -> list[dict] | None:
        """Update activity."""
        activity_url = ACTIVITY_MAP[activity][0].format(network_url)
        if resource != "network":
            activity_url = f"{activity_url}/{resource}"
        if resource == "profiles" and profile_id is not None:
            activity_url = f"{activity_url}/{profile_id}"
        start, end, cadence = self.define_period(
            period=ACTIVITY_MAP[activity][2],
            timezone=timezone,
        )
        json_data = {
            "start": start,
            "end": end,
            "cadence": cadence,
            "timezone": timezone,
        }
        if ACTIVITY_MAP[activity][1]:
            json_data["insight_type"] = ACTIVITY_MAP[activity][1]
        data = self.call(
            method=HTTPMethod.GET,
            url=activity_url,
            json=json_data,
        )
        return (
            data.get("insights", data.get("series", data.get("values")))
            if data
            else None
        )


class EeroUpdateConfig:
    """A class that describes an Eero update config."""

    def __init__(
        self,
        activity: dict | None = None,
        profiles: list | None = None,
        get_backup_access_points: bool = False,
        get_devices: bool = False,
        get_release_notes: bool = False,
    ) -> None:
        """Initialize."""
        self.activity: dict = activity or {}
        self.profiles: list = profiles or []
        self.get_backup_access_points = get_backup_access_points
        self.get_devices = get_devices
        self.get_profiles = bool(profiles)
        self.get_release_notes = get_release_notes
