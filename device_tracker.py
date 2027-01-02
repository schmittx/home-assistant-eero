"""Support for Eero device tracker entities."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, override

from homeassistant.components.device_tracker import (
    DOMAIN as DEVICE_TRACKER_DOMAIN,
    BaseScannerEntity,
    ScannerEntity,
    ScannerEntityDescription,
    SourceType,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import EeroDataUpdateCoordinator
from .api.resources.client import EeroClient
from .api.resources.profile import EeroProfile
from .const import (
    ATTR_BAND,
    ATTR_BANDWIDTH_RECEIVE,
    ATTR_BANDWIDTH_TRANSMIT,
    ATTR_CHANNEL,
    CONF_CONSIDER_HOME,
    CONF_MISCELLANEOUS,
    CONF_NETWORKS,
    CONF_PROFILES,
    CONF_RESOURCES,
    DATA_COORDINATOR,
    DOMAIN as EERO_DOMAIN,
)
from .entity import EeroEntity, EeroEntityDescription
from .util import client_allowed, premium_confirmed

ATTR_MANUFACTURER = "manufacturer"


@dataclass(frozen=True)
class EeroDeviceTrackerEntityDescription(
    EeroEntityDescription, ScannerEntityDescription
):
    """Class to describe an Eero device tracker entity."""

    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC
    source_type: SourceType = SourceType.ROUTER


DEVICE_TRACKER_DESCRIPTIONS: list[EeroDeviceTrackerEntityDescription] = [
    EeroDeviceTrackerEntityDescription(
        key="device_tracker",
        name="Device Tracker",
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up an Eero device tracker entity based on a config entry."""
    entry = hass.data[EERO_DOMAIN][config_entry.entry_id]
    coordinator = entry[DATA_COORDINATOR]
    entities: list[EeroClientDeviceTrackerEntity | EeroProfileDeviceTrackerEntity] = []

    for network in coordinator.data.networks:
        if network.id in entry[CONF_NETWORKS]:
            for profile in network.profiles:
                if profile.id in entry[CONF_RESOURCES][network.id][CONF_PROFILES]:
                    entities.extend(
                        EeroProfileDeviceTrackerEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=profile.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in DEVICE_TRACKER_DESCRIPTIONS
                        if premium_confirmed(
                            description.premium_type, network.premium_enabled
                        )
                    )

            for client in network.clients:
                if client_allowed(client, entry[CONF_RESOURCES][network.id]):
                    entities.extend(
                        EeroClientDeviceTrackerEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=client.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in DEVICE_TRACKER_DESCRIPTIONS
                        if premium_confirmed(
                            description.premium_type, network.premium_enabled
                        )
                    )

    _async_migrate_mac_unique_ids(hass, entities)
    async_add_entities(entities)


@callback
def _async_migrate_mac_unique_ids(
    hass: HomeAssistant,
    entities: list[EeroClientDeviceTrackerEntity | EeroProfileDeviceTrackerEntity],
) -> None:
    """Give client trackers registered by 1.11.0 their own unique ID back.

    1.11.0 registered them by MAC address. An entry from before 1.11.0 that
    still exists is used again as it is, and the newer one is left alone.
    """
    entity_registry = er.async_get(hass)
    for entity in entities:
        if (
            not isinstance(entity, EeroClientDeviceTrackerEntity)
            or not entity.unique_id
            or not entity.mac_address
        ):
            continue
        entity_id = entity_registry.async_get_entity_id(
            DEVICE_TRACKER_DOMAIN, EERO_DOMAIN, entity.mac_address
        )
        if entity_id and not entity_registry.async_get_entity_id(
            DEVICE_TRACKER_DOMAIN, EERO_DOMAIN, entity.unique_id
        ):
            entity_registry.async_update_entity(
                entity_id, new_unique_id=entity.unique_id
            )


class EeroProfileDeviceTrackerEntity(EeroEntity, BaseScannerEntity):
    """Representation of an Eero profile device tracker entity."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    entity_description: EeroDeviceTrackerEntityDescription

    def __init__(
        self,
        coordinator: EeroDataUpdateCoordinator,
        config_entry: ConfigEntry,
        network_id: str,
        resource_id: str,
        description: EeroDeviceTrackerEntityDescription,
        miscellaneous: dict[str, Any],
    ) -> None:
        """Initialize device."""
        super().__init__(
            coordinator,
            config_entry,
            network_id,
            resource_id,
            description,
            miscellaneous,
        )
        self.consider_home: timedelta = timedelta(
            minutes=miscellaneous[CONF_CONSIDER_HOME]
        )
        self.last_seen: datetime | None = None

    @property
    @override
    def is_connected(self) -> bool | None:
        """Return true if the device is connected to the network."""
        if self.consider_home and isinstance(self.resource, (EeroClient, EeroProfile)):
            if not self.resource.connected:
                return bool(
                    self.last_seen
                    and (dt_util.utcnow() - self.last_seen) < self.consider_home
                )
            self.last_seen = dt_util.utcnow()
            return True
        return (
            self.resource.connected
            if isinstance(self.resource, (EeroClient, EeroProfile))
            else None
        )

    @property
    @override
    def source_type(self) -> SourceType:
        """Return the source type, eg gps or router, of the device."""
        return self.entity_description.source_type


class EeroClientDeviceTrackerEntity(EeroProfileDeviceTrackerEntity, ScannerEntity):
    """Representation of an Eero client device tracker entity."""

    _attr_entity_registry_enabled_default = True
    entity_description: EeroDeviceTrackerEntityDescription

    @property
    @override
    def unique_id(self) -> str | None:
        """Return the unique ID set by EeroEntity.

        ScannerEntity returns the MAC address here instead.
        """
        return self._attr_unique_id

    @property
    @override
    def ip_address(self) -> str | None:
        """Return the primary ip address of the device."""
        if isinstance(self.resource, EeroClient):
            return self.resource.ip_address
        return None

    @property
    @override
    def mac_address(self) -> str | None:
        """Return the mac address of the device."""
        if isinstance(self.resource, EeroClient):
            return self.resource.mac_address
        return None

    @property
    @override
    def hostname(self) -> str | None:
        """Return hostname of the device."""
        if isinstance(self.resource, EeroClient):
            return self.resource.hostname
        return None

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Return entity specific state attributes.

        Implemented by platform classes. Convention for attribute names
        is lowercase snake_case.
        """
        attrs: dict[str, Any] = {}
        if self.network and self.is_connected and isinstance(self.resource, EeroClient):
            attrs["connected_to"] = self.resource.source_location
            attrs["connection_type"] = self.resource.connection_type
            if manufacturer := self.resource.manufacturer:
                attrs[ATTR_MANUFACTURER] = manufacturer
            attrs["network_name"] = self.network.name
            if self.resource.wireless:
                frequency, frequency_unit = self.resource.interface_frequency
                if frequency and frequency_unit:
                    attrs[ATTR_BAND] = f"{frequency} {frequency_unit}"
                if channel_width_rx := self.resource.channel_width_rx:
                    attrs[ATTR_BANDWIDTH_RECEIVE] = channel_width_rx
                if channel_width_tx := self.resource.channel_width_tx:
                    attrs[ATTR_BANDWIDTH_TRANSMIT] = channel_width_tx
                if self.resource.channel is not None:
                    attrs[ATTR_CHANNEL] = self.resource.channel
        return attrs
