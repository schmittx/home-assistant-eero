"""Support for Eero device tracker entities."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, final

from homeassistant.components.device_tracker import (
    ATTR_HOST_NAME,
    ATTR_IP,
    ATTR_MAC,
    ATTR_SOURCE_TYPE,
    SourceType,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_HOME, STATE_NOT_HOME, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.util import dt as dt_util

from . import EeroDataUpdateCoordinator
from .api.client import EeroClient
from .api.profile import EeroProfile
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
class EeroDeviceTrackerEntityDescription(EeroEntityDescription):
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
    entities: list[EeroDeviceTrackerEntity] = []

    for network in coordinator.data.networks:
        if network.id in entry[CONF_NETWORKS]:
            for profile in network.profiles:
                if profile.id in entry[CONF_RESOURCES][network.id][CONF_PROFILES]:
                    entities.extend(
                        EeroDeviceTrackerEntity(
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
                        EeroDeviceTrackerEntity(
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

    async_add_entities(entities)


class EeroDeviceTrackerEntity(EeroEntity):
    """Representation of an Eero device tracker entity."""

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
    def source_type(self) -> SourceType | str:
        """Return the source type, eg gps or router, of the device."""
        return self.entity_description.source_type

    @property
    def ip_address(self) -> str | None:
        """Return the primary ip address of the device."""
        if isinstance(self.resource, EeroClient):
            return self.resource.ip_address
        return None

    @property
    def mac_address(self) -> str | None:
        """Return the mac address of the device."""
        if isinstance(self.resource, EeroClient):
            return self.resource.mac_address
        return None

    @property
    def hostname(self) -> str | None:
        """Return hostname of the device."""
        if isinstance(self.resource, EeroClient):
            return self.resource.hostname
        return None

    @property
    def state(self) -> str:
        """Return the state of the device."""
        if self.is_connected:
            return STATE_HOME
        return STATE_NOT_HOME

    @final
    @property
    def state_attributes(self) -> dict[str, StateType]:
        """Return the device state attributes."""
        attr: dict[str, StateType] = {ATTR_SOURCE_TYPE: self.source_type}
        if ip_address := self.ip_address:
            attr[ATTR_IP] = ip_address
        if mac_address := self.mac_address:
            attr[ATTR_MAC] = mac_address
        if hostname := self.hostname:
            attr[ATTR_HOST_NAME] = hostname
        return attr

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """Return entity specific state attributes.

        Implemented by platform classes. Convention for attribute names
        is lowercase snake_case.
        """
        attrs = {}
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
