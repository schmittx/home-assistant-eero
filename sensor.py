"""Support for Eero sensor entities."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfDataRate,
    UnitOfInformation,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from .api.const import DeviceCategory, State
from .api.resources.backup_network import EeroBackupNetwork
from .api.resources.eero import EeroDevice
from .api.resources.network import EeroNetwork
from .api.resources.profile import EeroProfile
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
    CONF_PROFILES,
    CONF_RESOURCES,
    DATA_COORDINATOR,
    DOMAIN as EERO_DOMAIN,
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
            (getattr(resource, key)[0] or 0) + (getattr(resource, key)[1] or 0)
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
            (getattr(resource, key)[0] or 0) + (getattr(resource, key)[1] or 0)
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
            (getattr(resource, key)[0] or 0) + (getattr(resource, key)[1] or 0)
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


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up an Eero sensor entity based on a config entry."""
    entry = hass.data[EERO_DOMAIN][config_entry.entry_id]
    coordinator = entry[DATA_COORDINATOR]
    entities: list[EeroSensorEntity] = []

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
