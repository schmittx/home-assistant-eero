"""The Eero integration."""

from .api.resources.client import EeroClient
from .const import (
    CONF_FILTER_EXCLUDE,
    CONF_FILTER_INCLUDE,
    CONF_WIRED_CLIENTS,
    CONF_WIRED_CLIENTS_FILTER,
    CONF_WIRELESS_CLIENTS,
    CONF_WIRELESS_CLIENTS_FILTER,
    DOMAIN,
)


def client_allowed(client: EeroClient, resources: dict) -> bool:
    """Validate client against configuration."""
    return any(
        [
            all(
                [
                    not client.wireless,
                    client.id in resources[CONF_WIRED_CLIENTS],
                    resources[CONF_WIRED_CLIENTS_FILTER] == CONF_FILTER_INCLUDE,
                ]
            ),
            all(
                [
                    not client.wireless,
                    client.id not in resources[CONF_WIRED_CLIENTS],
                    resources[CONF_WIRED_CLIENTS_FILTER] == CONF_FILTER_EXCLUDE,
                ]
            ),
            all(
                [
                    client.wireless,
                    client.id in resources[CONF_WIRELESS_CLIENTS],
                    resources[CONF_WIRELESS_CLIENTS_FILTER] == CONF_FILTER_INCLUDE,
                ]
            ),
            all(
                [
                    client.wireless,
                    client.id not in resources[CONF_WIRELESS_CLIENTS],
                    resources[CONF_WIRELESS_CLIENTS_FILTER] == CONF_FILTER_EXCLUDE,
                ]
            ),
        ]
    )


def generate_device_identifier(identifier: int | str) -> tuple[str, str]:
    """Generate device identifier."""
    return (DOMAIN, str(identifier))


def activity_confirmed(activity_type: bool, key: str, conf: list) -> bool:
    """Validate activity type."""
    return any(
        [
            activity_type and key in conf,
            not activity_type,
        ]
    )


def premium_confirmed(premium_type: bool, premium_enabled: bool) -> bool:
    """Validate premium status."""
    return any(
        [
            premium_type and premium_enabled,
            not premium_type,
        ]
    )


def wireless_confirmed(wireless_only: bool, wireless: bool) -> bool:
    """Validate wireless type."""
    return any(
        [
            wireless_only and wireless,
            not wireless_only,
        ]
    )
