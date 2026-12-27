"""Support for Eero sensor entities."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
import inspect
import logging
import os
import re
import subprocess
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfDataRate,
    UnitOfInformation,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

try:
    # Reuse the core ping integration's icmplib-based implementation.
    from homeassistant.components.ping.helpers import ICMP_TIMEOUT, async_ping
except Exception:  # pragma: no cover - older HA without ping helpers
    ICMP_TIMEOUT = 2
    async_ping = None  # type: ignore[assignment]

try:
    _CORE_PING_ACCEPTS_PRIVILEGED = (
        async_ping is not None
        and "privileged" in inspect.signature(async_ping).parameters
    )
except (TypeError, ValueError):  # pragma: no cover - signature introspection failed
    _CORE_PING_ACCEPTS_PRIVILEGED = False

_LOGGER = logging.getLogger(__name__)

from .api.backup_network import EeroBackupNetwork
from .api.const import DeviceCategory, State
from .api.eero import EeroDevice
from .api.network import EeroNetwork
from .api.profile import EeroProfile
from .const import (
    CONF_ACTIVITY,
    CONF_ACTIVITY_CLIENTS,
    CONF_ACTIVITY_EEROS,
    CONF_ACTIVITY_NETWORK,
    CONF_ACTIVITY_PROFILES,
    CONF_BACKUP_NETWORKS,
    CONF_EEROS,
    CONF_MISCELLANEOUS,
    CONF_NETWORKS,
    CONF_PING_COUNT,
    CONF_PING_INTERVAL,
    CONF_PROFILES,
    CONF_RESOURCES,
    DATA_COORDINATOR,
    DATA_PING_COORDINATORS,
    DOMAIN as EERO_DOMAIN,
    PingCount,
    PingInterval,
)
from .entity import EeroEntity, EeroEntityDescription
from .util import (
    activity_confirmed,
    client_allowed,
    premium_confirmed,
    wireless_confirmed,
)

SIGNAL_STRENGTH_UNIT_MAP = {
    "dBm": SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
}

SPEED_UNIT_MAP = {
    "Kbps": UnitOfDataRate.KILOBITS_PER_SECOND,
    "Mbps": UnitOfDataRate.MEGABITS_PER_SECOND,
    "Gbps": UnitOfDataRate.GIGABITS_PER_SECOND,
}


@dataclass(frozen=True)
class EeroSensorEntityDescription(EeroEntityDescription, SensorEntityDescription):
    """Class to describe an Eero sensor entity."""

    native_unit_of_measurement: Callable | str | None = None
    native_value: Callable = getattr
    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC
    activity_type: bool = False
    wireless_only: bool = False


SENSOR_DESCRIPTIONS: list[EeroSensorEntityDescription] = [
    EeroSensorEntityDescription(
        key="ad_block_status",
        name="Ad Blocking Status",
        device_class=SensorDeviceClass.ENUM,
        options=[State.DISABLED, State.NETWORK, State.PROFILE],
        premium_type=True,
    ),
    EeroSensorEntityDescription(
        key="adblock_day",
        name="Ad Blocks Day",
        native_unit_of_measurement="ads",
        state_class=SensorStateClass.TOTAL_INCREASING,
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="adblock_week",
        name="Ad Blocks Week",
        native_unit_of_measurement="ads",
        state_class=SensorStateClass.TOTAL_INCREASING,
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="adblock_month",
        name="Ad Blocks Month",
        native_unit_of_measurement="ads",
        state_class=SensorStateClass.TOTAL_INCREASING,
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="blocked_day",
        name="Threat Blocks Day",
        native_unit_of_measurement="threats",
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_value=lambda resource, key: (
            getattr(resource, key)["blocked"]
            if isinstance(resource, EeroNetwork)
            else getattr(resource, key)
        ),
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="blocked_week",
        name="Threat Blocks Week",
        native_unit_of_measurement="threats",
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_value=lambda resource, key: (
            getattr(resource, key)["blocked"]
            if isinstance(resource, EeroNetwork)
            else getattr(resource, key)
        ),
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="blocked_month",
        name="Threat Blocks Month",
        native_unit_of_measurement="threats",
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_value=lambda resource, key: (
            getattr(resource, key)["blocked"]
            if isinstance(resource, EeroNetwork)
            else getattr(resource, key)
        ),
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="connected_clients_count",
        name="Connected Clients",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="clients",
    ),
    EeroSensorEntityDescription(
        key="connected_guest_clients_count",
        name="Connected Guest Clients",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="clients",
    ),
    EeroSensorEntityDescription(
        key="data_usage_day",
        name="Data Usage Day",
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_value=lambda resource, key: (
            getattr(resource, key)[0] + getattr(resource, key)[1]
        ),
        native_unit_of_measurement=UnitOfInformation.BYTES,
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="data_usage_week",
        name="Data Usage Week",
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_value=lambda resource, key: (
            getattr(resource, key)[0] + getattr(resource, key)[1]
        ),
        native_unit_of_measurement=UnitOfInformation.BYTES,
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="data_usage_month",
        name="Data Usage Month",
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_value=lambda resource, key: (
            getattr(resource, key)[0] + getattr(resource, key)[1]
        ),
        native_unit_of_measurement=UnitOfInformation.BYTES,
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="gateway_ip_address",
        name="Gateway IP Address",
        extra_attrs={
            "mac_address": lambda resource: resource.gateway_mac_address,
            "name": lambda resource: resource.gateway_name,
        },
    ),
    EeroSensorEntityDescription(
        key="inspected_day",
        name="Scans Day",
        native_unit_of_measurement="scans",
        state_class=SensorStateClass.TOTAL_INCREASING,
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="inspected_week",
        name="Scans Week",
        native_unit_of_measurement="scans",
        state_class=SensorStateClass.TOTAL_INCREASING,
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="inspected_month",
        name="Scans Month",
        native_unit_of_measurement="scans",
        state_class=SensorStateClass.TOTAL_INCREASING,
        activity_type=True,
    ),
    EeroSensorEntityDescription(
        key="ip_address",
        name="IP Address",
        icon="mdi:ip-network",
    ),
    EeroSensorEntityDescription(
        key="last_active",
        name="Last Active",
        device_class=SensorDeviceClass.TIMESTAMP,
    ),
    EeroSensorEntityDescription(
        key="mac_address",
        name="MAC Address",
        icon="mdi:identifier",
    ),
    EeroSensorEntityDescription(
        key="public_ip_address",
        name="Public IP Address",
    ),
    EeroSensorEntityDescription(
        key="thread_channel",
        name="Thread Channel",
        icon="mdi:radio-tower",
    ),
    EeroSensorEntityDescription(
        key="thread_name",
        name="Thread Network Name",
        icon="mdi:lan",
    ),
    EeroSensorEntityDescription(
        key="thread_pan_id",
        name="Thread PAN ID",
        icon="mdi:identifier",
    ),
    EeroSensorEntityDescription(
        key="thread_xpan_id",
        name="Thread Extended PAN ID",
        icon="mdi:identifier",
    ),
    EeroSensorEntityDescription(
        key="signal",
        name="Signal Strength",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        native_value=lambda resource, key: getattr(resource, key)[0],
        native_unit_of_measurement=lambda resource, key: SIGNAL_STRENGTH_UNIT_MAP.get(
            getattr(resource, key)[1], getattr(resource, key)[1]
        ),
        wireless_only=True,
    ),
    EeroSensorEntityDescription(
        key="signal_bars",
        name="Signal Bars",
        icon="mdi:wifi",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="bars",
        wireless_only=True,
    ),
    EeroSensorEntityDescription(
        key="speed_down",
        name="Download Speed",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_value=lambda resource, key: getattr(resource, key)[0],
        native_unit_of_measurement=lambda resource, key: SPEED_UNIT_MAP.get(
            getattr(resource, key)[1], getattr(resource, key)[1]
        ),
        extra_attrs={
            "last_updated": lambda resource: resource.speed_date,
        },
    ),
    EeroSensorEntityDescription(
        key="speed_up",
        name="Upload Speed",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_value=lambda resource, key: getattr(resource, key)[0],
        native_unit_of_measurement=lambda resource, key: SPEED_UNIT_MAP.get(
            getattr(resource, key)[1], getattr(resource, key)[1]
        ),
        extra_attrs={
            "last_updated": lambda resource: resource.speed_date,
        },
    ),
    EeroSensorEntityDescription(
        key="status",
        name="Status",
    ),
    EeroSensorEntityDescription(
        key="usage_down",
        name="Download Rate",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.MEGABITS_PER_SECOND,
    ),
    EeroSensorEntityDescription(
        key="usage_up",
        name="Upload Rate",
        device_class=SensorDeviceClass.DATA_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDataRate.MEGABITS_PER_SECOND,
    ),
    EeroSensorEntityDescription(
        key="wan_router_ip_address",
        name="WAN Router IP Address",
        extra_attrs={
            "subnet_mask": lambda resource: resource.wan_subnet_mask,
        },
    ),
]


@dataclass(frozen=True)
class EeroPingSensorEntityDescription(EeroEntityDescription, SensorEntityDescription):
    """Class to describe an Eero ping sensor entity."""

    data_key: str = ""
    entity_registry_enabled_default: bool = False
    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC


PING_DESCRIPTIONS: list[EeroPingSensorEntityDescription] = [
    EeroPingSensorEntityDescription(
        key="ping_round_trip_time_avg",
        name="Average round trip time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        data_key="avg",
    ),
    EeroPingSensorEntityDescription(
        key="ping_loss",
        name="Packet loss",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        data_key="loss",
    ),
]


def _system_ping(host: str, count: int) -> dict[str, Any] | None:
    """Ping using the system binary (fallback when core ping helpers are absent)."""
    if os.name == "nt":
        command = ["ping", "-n", str(count), "-w", "2000", host]
    else:
        command = ["ping", "-c", str(count), "-W", "2", host]
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=ICMP_TIMEOUT * count + 5
        )
    except (OSError, subprocess.SubprocessError):
        return None
    output = result.stdout or ""
    avg_match = (
        re.search(r"Average\s*=\s*([\d.]+)ms", output)
        or re.search(r"rtt min/avg/max/mdev\s*=\s*[\d.]+\/([\d.]+)\/", output)
        or re.search(r"round-trip min/avg/max\s*=\s*[\d.]+\/([\d.]+)\/", output)
    )
    loss_match = re.search(r"([\d.]+)%\s*(?:packet\s*)?loss", output, re.IGNORECASE)
    if not avg_match and not loss_match:
        return {"loss": 100.0, "host": host, "count": count}
    data: dict[str, Any] = {"host": host, "count": count}
    if avg_match:
        data["avg"] = float(avg_match.group(1))
    if loss_match:
        data["loss"] = float(loss_match.group(1))
    return data


def _core_ping_privileged() -> bool:
    """Return whether raw ICMP sockets are available (root on POSIX)."""
    geteuid = getattr(os, "geteuid", None)
    return bool(geteuid and geteuid() == 0)


async def _async_core_ping(host: str, count: int) -> Any:
    """Call the core ping helper, passing ``privileged`` when it accepts it."""
    kwargs: dict[str, Any] = {"count": count, "timeout": ICMP_TIMEOUT}
    if _CORE_PING_ACCEPTS_PRIVILEGED:
        kwargs["privileged"] = _core_ping_privileged()
    return await async_ping(host, **kwargs)


class EeroPingCoordinator(DataUpdateCoordinator[dict[str, Any] | None]):
    """Shared ping polling for one Eero device.

    Reads the device's most recent IP address from the Eero coordinator on
    every poll, so a changed address is picked up automatically. The last
    known address is cached and kept pinging even when the eero cloud API
    stops refreshing (e.g. expired credentials), so pinging only needs the
    last known IP. Returns None (no ping attempted) only when no address
    has ever been seen.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        eero_coordinator: Any,
        network_id: str,
        resource_id: str,
        ping_interval: int,
        ping_count: int,
    ) -> None:
        """Initialize the ping coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=f"Eero ping ({resource_id})",
            update_interval=timedelta(seconds=int(ping_interval)),
        )
        self.eero_coordinator = eero_coordinator
        self.network_id = network_id
        self.resource_id = resource_id
        # NumberSelector values are stored as floats (e.g. 3.0); async_ping
        # requires an int count.
        self.ping_count = int(ping_count)
        self._host: str | None = None
        # Seed the last-known address from the current (possibly stale)
        # eero data so the first refresh can ping without a fresh API poll.
        if (device := self._resolve_device()) and device.ip_address:
            self._host = device.ip_address

    @property
    def host(self) -> str | None:
        """Return the IP address last pinged."""
        return self._host

    def _resolve_device(self) -> EeroDevice | None:
        if not self.eero_coordinator.data:
            return None
        for network in self.eero_coordinator.data.networks:
            if network.id == self.network_id:
                for eero in network.eeros:
                    if eero.id == self.resource_id:
                        return eero
        return None

    async def _async_update_data(self) -> dict[str, Any] | None:
        # Prefer the freshest address, but fall back to the last known one
        # when the eero API data is missing or stale.
        if (device := self._resolve_device()) and device.ip_address:
            self._host = device.ip_address
        if not self._host:
            return None
        host = self._host
        if async_ping is not None:
            try:
                data = await _async_core_ping(host, self.ping_count)
            except Exception as err:  # noqa: BLE001 - ping errors: unavailable
                _LOGGER.warning(
                    "Ping failed for Eero device %s at %s: %s",
                    self.resource_id,
                    host,
                    err,
                )
                return None
            _LOGGER.debug(
                "Ping %s: reachable=%s loss=%s",
                host,
                data.is_alive,
                data.packet_loss * 100,
            )
            if not data.is_alive:
                # No replies is still a measurement: 100% loss (mirrors core ping).
                return {
                    "loss": data.packet_loss * 100,
                    "host": host,
                    "count": self.ping_count,
                    "packets_sent": data.packets_sent,
                    "packets_received": data.packets_received,
                }
            return {
                "min": data.min_rtt,
                "max": data.max_rtt,
                "avg": data.avg_rtt,
                "jitter": data.jitter,
                "loss": data.packet_loss * 100,
                "host": host,
                "count": self.ping_count,
                "packets_sent": data.packets_sent,
                "packets_received": data.packets_received,
            }
        return await self.hass.async_add_executor_job(
            _system_ping, host, self.ping_count
        )


def _ping_coordinator_registry(
    hass: HomeAssistant, entry_id: str
) -> dict[tuple[str, str], list[Any]]:
    entry_data = hass.data.setdefault(EERO_DOMAIN, {}).setdefault(entry_id, {})
    return entry_data.setdefault(DATA_PING_COORDINATORS, {})


async def _acquire_ping_coordinator(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    eero_coordinator: Any,
    network_id: str,
    resource_id: str,
    ping_interval: int,
    ping_count: int,
) -> EeroPingCoordinator:
    """Return the shared ping coordinator, starting it on first use."""
    registry = _ping_coordinator_registry(hass, config_entry.entry_id)
    key = (network_id, resource_id)
    if key in registry:
        registry[key][1] += 1
        return registry[key][0]
    coordinator = EeroPingCoordinator(
        hass,
        config_entry,
        eero_coordinator,
        network_id,
        resource_id,
        ping_interval,
        ping_count,
    )
    registry[key] = [coordinator, 1]
    _LOGGER.info(
        "Starting ping for Eero device %s (host: %s, every %s seconds, count %s)",
        resource_id,
        coordinator.host,
        ping_interval,
        ping_count,
    )
    # Plain refresh: a failed first ping must not abort adding the entity.
    await coordinator.async_refresh()
    return coordinator


def _release_ping_coordinator(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    network_id: str,
    resource_id: str,
) -> None:
    """Stop the shared ping coordinator when its last enabled sensor goes away."""
    registry = _ping_coordinator_registry(hass, config_entry.entry_id)
    key = (network_id, resource_id)
    if key not in registry:
        return
    registry[key][1] -= 1
    if registry[key][1] <= 0:
        coordinator = registry.pop(key)[0]
        coordinator.async_stop()


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up an Eero sensor entity based on a config entry."""
    entry = hass.data[EERO_DOMAIN][config_entry.entry_id]
    coordinator = entry[DATA_COORDINATOR]
    # NumberSelector stores these as floats (e.g. 30.0 / 3.0); normalize
    # to ints before they reach timedelta / async_ping.
    ping_interval = int(
        config_entry.options.get(
            CONF_PING_INTERVAL,
            config_entry.data.get(CONF_PING_INTERVAL, PingInterval.DEFAULT),
        )
    )
    ping_count = int(
        config_entry.options.get(
            CONF_PING_COUNT, config_entry.data.get(CONF_PING_COUNT, PingCount.DEFAULT)
        )
    )
    entities: list[EeroSensorEntity] = []
    ping_entities: list[EeroPingSensorEntity] = []

    for network in coordinator.data.networks:
        if network.id in entry[CONF_NETWORKS]:
            activity = entry[CONF_ACTIVITY].get(network.id, {})
            entities.extend(
                EeroSensorEntity(
                    coordinator=coordinator,
                    config_entry=config_entry,
                    network_id=network.id,
                    resource_id=None,
                    description=description,
                    miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                )
                for description in SENSOR_DESCRIPTIONS
                if all(
                    [
                        hasattr(network, description.key),
                        activity_confirmed(
                            description.activity_type,
                            description.key,
                            activity.get(CONF_ACTIVITY_NETWORK, []),
                        ),
                        premium_confirmed(
                            description.premium_type, network.premium_enabled
                        ),
                    ]
                )
            )

            for backup_network in network.backup_networks:
                if (
                    backup_network.id
                    in entry[CONF_RESOURCES][network.id][CONF_BACKUP_NETWORKS]
                ):
                    entities.extend(
                        EeroSensorEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=backup_network.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in SENSOR_DESCRIPTIONS
                        if hasattr(backup_network, description.key)
                    )

            for eero in network.eeros:
                if eero.id in entry[CONF_RESOURCES][network.id][CONF_EEROS]:
                    ping_entities.extend(
                        EeroPingSensorEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=eero.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                            ping_interval=ping_interval,
                            ping_count=ping_count,
                        )
                        for description in PING_DESCRIPTIONS
                    )
                    entities.extend(
                        EeroSensorEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=eero.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in SENSOR_DESCRIPTIONS
                        if all(
                            [
                                hasattr(eero, description.key),
                                activity_confirmed(
                                    description.activity_type,
                                    description.key,
                                    activity.get(CONF_ACTIVITY_EEROS, []),
                                ),
                                premium_confirmed(
                                    description.premium_type, network.premium_enabled
                                ),
                            ]
                        )
                    )

            for profile in network.profiles:
                if profile.id in entry[CONF_RESOURCES][network.id][CONF_PROFILES]:
                    entities.extend(
                        EeroSensorEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=profile.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in SENSOR_DESCRIPTIONS
                        if all(
                            [
                                hasattr(profile, description.key),
                                activity_confirmed(
                                    description.activity_type,
                                    description.key,
                                    activity.get(CONF_ACTIVITY_PROFILES, []),
                                ),
                                premium_confirmed(
                                    description.premium_type, network.premium_enabled
                                ),
                            ]
                        )
                    )

            for client in network.clients:
                if client_allowed(client, entry[CONF_RESOURCES][network.id]):
                    entities.extend(
                        EeroSensorEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=client.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in SENSOR_DESCRIPTIONS
                        if all(
                            [
                                hasattr(client, description.key),
                                activity_confirmed(
                                    description.activity_type,
                                    description.key,
                                    activity.get(CONF_ACTIVITY_CLIENTS, []),
                                ),
                                premium_confirmed(
                                    description.premium_type, network.premium_enabled
                                ),
                                wireless_confirmed(
                                    description.wireless_only, client.wireless
                                ),
                            ]
                        )
                    )

    async_add_entities(entities)
    async_add_entities(ping_entities)


class EeroSensorEntity(EeroEntity, SensorEntity):
    """Representation of an Eero sensor entity."""

    entity_description: EeroSensorEntityDescription

    @property
    def native_value(self) -> StateType | datetime:
        """Return the value reported by the sensor."""
        return self.entity_description.native_value(
            self.resource, self.entity_description.key
        )

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Return the unit of measurement of the sensor, if any."""
        if callable(self.entity_description.native_unit_of_measurement):
            return self.entity_description.native_unit_of_measurement(
                self.resource, self.entity_description.key
            )
        return self.entity_description.native_unit_of_measurement

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Return entity specific state attributes.

        Implemented by platform classes. Convention for attribute names
        is lowercase snake_case.
        """
        attrs = {}
        if self.entity_description.extra_attrs:
            for key, func in self.entity_description.extra_attrs.items():
                attrs[key] = func(self.resource)
        if self.entity_description.key.startswith("blocked") and isinstance(
            self.resource, EeroNetwork
        ):
            data = getattr(self.resource, self.entity_description.key)
            attrs = {key: value for key, value in data.items() if key != "blocked"}
        if self.entity_description.key.startswith("data_usage"):
            attrs["download"], attrs["upload"] = getattr(
                self.resource, self.entity_description.key
            )
        if self.entity_description.key.endswith("clients_count"):
            if isinstance(self.resource, (EeroDevice, EeroProfile)):
                attrs["clients"] = sorted(self.resource.connected_clients_names)
            for category in DeviceCategory:
                attr = f"{self.entity_description.key}_{category.value}"
                if hasattr(self.resource, attr):
                    attrs[category.value] = getattr(self.resource, attr)
        if self.entity_description.key == "status" and isinstance(
            self.resource, EeroBackupNetwork
        ):
            attrs["checked"] = self.resource.checked
            if self.state == State.FAILURE:
                failure_reason = self.resource.failure_reason
                if failure_reason and isinstance(failure_reason, str):
                    attrs["failure_reason"] = failure_reason.lower()
        return attrs


class EeroPingSensorEntity(EeroEntity, SensorEntity):
    """Representation of an Eero ping sensor entity (disabled by default)."""

    entity_description: EeroPingSensorEntityDescription
    _attr_should_poll = False

    def __init__(
        self,
        coordinator: Any,
        config_entry: ConfigEntry,
        network_id: str,
        resource_id: str | None,
        description: EeroPingSensorEntityDescription,
        miscellaneous: dict[str, Any],
        ping_interval: int,
        ping_count: int,
    ) -> None:
        """Initialize the ping sensor."""
        super().__init__(
            coordinator, config_entry, network_id, resource_id, description, miscellaneous
        )
        self.config_entry = config_entry
        self.ping_interval = ping_interval
        self.ping_count = ping_count
        self._ping_coordinator: EeroPingCoordinator | None = None

    async def async_added_to_hass(self) -> None:
        """Start shared ping polling only when this sensor is enabled."""
        await super().async_added_to_hass()
        if not self.enabled or self.resource_id is None:
            _LOGGER.debug(
                "Ping sensor %s not starting ping polling (enabled: %s)",
                self.entity_description.key,
                self.enabled,
            )
            return
        self._ping_coordinator = await _acquire_ping_coordinator(
            self.hass,
            self.config_entry,
            self.coordinator,
            self.network_id,
            self.resource_id,
            self.ping_interval,
            self.ping_count,
        )
        self.async_on_remove(
            self._ping_coordinator.async_add_listener(self.async_write_ha_state)
        )
        self.async_write_ha_state()

    def async_will_remove_from_hass(self) -> None:
        """Stop shared ping polling when its last enabled sensor is removed."""
        if self._ping_coordinator is not None and self.resource_id is not None:
            _release_ping_coordinator(
                self.hass, self.config_entry, self.network_id, self.resource_id
            )
            self._ping_coordinator = None
        super().async_will_remove_from_hass()

    @property
    def available(self) -> bool:
        """Return True if the ping coordinator has a value for this metric."""
        if self._ping_coordinator is None or not self._ping_coordinator.data:
            return False
        return self.entity_description.data_key in self._ping_coordinator.data

    @property
    def native_value(self) -> float | None:
        """Return the value reported by the sensor."""
        if not self._ping_coordinator or not self._ping_coordinator.data:
            return None
        return self._ping_coordinator.data.get(self.entity_description.data_key)

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Return ping-specific state attributes."""
        if not self._ping_coordinator or not self._ping_coordinator.data:
            return None
        data = self._ping_coordinator.data
        attrs: dict[str, Any] = {}
        for key in ("host", "count", "packets_sent", "packets_received", "min", "max", "jitter"):
            if key in data:
                attrs[key] = data[key]
        return attrs
