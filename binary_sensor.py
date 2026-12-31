"""Support for Eero binary sensor entities."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api.resources.client import EeroClient
from .const import (
    ATTR_BAND,
    ATTR_BANDWIDTH_RECEIVE,
    ATTR_BANDWIDTH_TRANSMIT,
    ATTR_CHANNEL,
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
from .util import client_allowed, premium_confirmed


@dataclass(frozen=True)
class EeroBinarySensorEntityDescription(
    EeroEntityDescription, BinarySensorEntityDescription
):
    """Class to describe an Eero binary sensor entity."""

    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC
    extra_attrs_wireless_only: dict[str, Callable] | None = None


BINARY_SENSOR_DESCRIPTIONS: list[EeroBinarySensorEntityDescription] = [
    EeroBinarySensorEntityDescription(
        key="block_apps_enabled",
        name="Block Apps",
        extra_attrs={
            "blocked_apps": lambda resource: sorted(resource.blocked_applications),
        },
    ),
    EeroBinarySensorEntityDescription(
        key="connected",
        name="Connected",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        extra_attrs_wireless_only={
            ATTR_BAND: lambda resource: (
                f"{resource.interface_frequency[0]} {resource.interface_frequency[1]}"
            ),
            ATTR_BANDWIDTH_RECEIVE: lambda resource: resource.channel_width_rx,
            ATTR_BANDWIDTH_TRANSMIT: lambda resource: resource.channel_width_tx,
            ATTR_CHANNEL: lambda resource: resource.channel,
        },
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up an Eero binary sensor entity based on a config entry."""
    entry = hass.data[EERO_DOMAIN][config_entry.entry_id]
    coordinator = entry[DATA_COORDINATOR]
    entities: list[EeroBinarySensorEntity] = []

    for network in coordinator.data.networks:
        if network.id in entry[CONF_NETWORKS]:
            entities.extend(
                EeroBinarySensorEntity(
                    coordinator=coordinator,
                    config_entry=config_entry,
                    network_id=network.id,
                    resource_id=None,
                    description=description,
                    miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                )
                for description in BINARY_SENSOR_DESCRIPTIONS
                if all(
                    [
                        hasattr(network, description.key),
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
                        EeroBinarySensorEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=backup_network.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in BINARY_SENSOR_DESCRIPTIONS
                        if hasattr(backup_network, description.key)
                    )

            for eero in network.eeros:
                if eero.id in entry[CONF_RESOURCES][network.id][CONF_EEROS]:
                    entities.extend(
                        EeroBinarySensorEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=eero.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in BINARY_SENSOR_DESCRIPTIONS
                        if all(
                            [
                                hasattr(eero, description.key),
                                premium_confirmed(
                                    description.premium_type, network.premium_enabled
                                ),
                            ]
                        )
                    )

            for profile in network.profiles:
                if profile.id in entry[CONF_RESOURCES][network.id][CONF_PROFILES]:
                    entities.extend(
                        EeroBinarySensorEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=profile.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in BINARY_SENSOR_DESCRIPTIONS
                        if all(
                            [
                                hasattr(profile, description.key),
                                premium_confirmed(
                                    description.premium_type, network.premium_enabled
                                ),
                            ]
                        )
                    )

            for client in network.clients:
                if client_allowed(client, entry[CONF_RESOURCES][network.id]):
                    entities.extend(
                        EeroBinarySensorEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=client.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in BINARY_SENSOR_DESCRIPTIONS
                        if all(
                            [
                                hasattr(client, description.key),
                                premium_confirmed(
                                    description.premium_type, network.premium_enabled
                                ),
                            ]
                        )
                    )

    async_add_entities(entities)


class EeroBinarySensorEntity(EeroEntity, BinarySensorEntity):
    """Representation of an Eero binary sensor entity."""

    entity_description: EeroBinarySensorEntityDescription

    @property
    def is_on(self) -> bool | None:
        """Return true if the binary sensor is on."""
        return getattr(self.resource, self.entity_description.key)

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Return entity specific state attributes.

        Implemented by platform classes. Convention for attribute names
        is lowercase snake_case.
        """
        attrs = {}
        if self.is_on:
            if self.entity_description.extra_attrs:
                for key, func in self.entity_description.extra_attrs.items():
                    attrs[key] = func(self.resource)
            if (
                self.entity_description.extra_attrs_wireless_only
                and isinstance(self.resource, EeroClient)
                and self.resource.wireless
            ):
                for (
                    key,
                    func,
                ) in self.entity_description.extra_attrs_wireless_only.items():
                    data = func(self.resource)
                    if data is not None:
                        attrs[key] = data
        return attrs
