"""Base class for Eero entities."""

from collections.abc import Callable
from dataclasses import dataclass
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EeroDataUpdateCoordinator
from .api.resources import EeroResource
from .api.resources.backup_network import EeroBackupNetwork
from .api.resources.client import EeroClient
from .api.resources.eero import EeroDevice, EeroDeviceBeacon
from .api.resources.network import EeroNetwork
from .api.resources.profile import EeroProfile
from .const import (
    CONF_PREFIX_NETWORK_NAME,
    CONF_SUFFIX_CONNECTION_TYPE,
    MANUFACTURER,
    Model,
)
from .util import generate_device_identifier

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.DEVICE_TRACKER,
    Platform.IMAGE,
    Platform.LIGHT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TIME,
    Platform.UPDATE,
]

_LOGGER = logging.getLogger(__name__)


class EeroEntity(CoordinatorEntity[EeroDataUpdateCoordinator]):
    """Representation of an Eero entity."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: EeroDataUpdateCoordinator,
        config_entry: ConfigEntry,
        network_id: str,
        resource_id: str | None,
        description: EeroEntityDescription,
        miscellaneous: dict[str, Any],
    ) -> None:
        """Initialize device."""
        super().__init__(coordinator)
        self.config_entry_id = config_entry.entry_id
        self.network_id = network_id
        self.resource_id = resource_id
        self.entity_description = description
        self.prefix_network_name = miscellaneous[CONF_PREFIX_NETWORK_NAME]
        self.suffix_connection_type = miscellaneous[CONF_SUFFIX_CONNECTION_TYPE]
        self._attr_unique_id = self._generate_unique_id()

    @property
    def network(self) -> EeroNetwork | None:
        """Return the state attributes."""
        networks = {network.id: network for network in self.coordinator.data.networks}
        return networks.get(self.network_id)

    @property
    def resource(self) -> EeroResource | None:
        """Return the state attributes."""
        if self.network:
            resources = {resource.id: resource for resource in self.network.resources}
            return resources.get(self.resource_id, self.network)
        return None

    @property
    def device_info(self) -> dr.DeviceInfo | None:
        """Return device specific attributes.

        Implemented by platform classes.
        """
        if self.network and self.network.id and self.resource and self.resource.id:
            if isinstance(self.resource, EeroNetwork):
                return dr.DeviceInfo(
                    entry_type=dr.DeviceEntryType.SERVICE,
                    identifiers={generate_device_identifier(self.resource.id)},
                    manufacturer=MANUFACTURER,
                    model=Model.NETWORK,
                    name=self.resource.name,
                )

            (
                entry_type,
                model,
                name,
                suggested_area,
                sw_version,
                hw_version,
                connections,
            ) = (
                None,
                None,
                self.resource.name,
                None,
                None,
                None,
                set(),
            )

            if isinstance(self.resource, (EeroBackupNetwork, EeroProfile)):
                entry_type = dr.DeviceEntryType.SERVICE
                model = (
                    Model.BACKUP_NETWORK
                    if isinstance(self.resource, EeroBackupNetwork)
                    else Model.PROFILE
                )

            if isinstance(self.resource, EeroClient):
                model = (
                    Model.CLIENT_WIRELESS
                    if self.resource.wireless
                    else Model.CLIENT_WIRED
                )
                if self.suffix_connection_type:
                    name = self.resource.name_connection_type

            if isinstance(self.resource, (EeroDevice, EeroDeviceBeacon)):
                model = self.resource.model
                suggested_area = self.resource.location
                sw_version = self.resource.os_version
                hw_version = self.resource.model_number

            if (
                isinstance(self.resource, (EeroClient, EeroDevice, EeroDeviceBeacon))
                and self.resource.mac_address
            ):
                connections = {(dr.CONNECTION_NETWORK_MAC, self.resource.mac_address)}

            if self.prefix_network_name:
                name = f"{self.network.name} {name}"

            return dr.DeviceInfo(
                connections=connections,
                entry_type=entry_type,
                hw_version=hw_version,
                identifiers={generate_device_identifier(self.resource.id)},
                manufacturer=MANUFACTURER,
                model=model,
                name=name,
                suggested_area=suggested_area,
                sw_version=sw_version,
                via_device_id=(
                    dr.async_get_device_id_by_identifier(
                        self.hass,
                        generate_device_identifier(self.network.id),
                        config_entry_id=self.config_entry_id,
                    )
                ),
            )
        return None

    @property
    def name(self) -> str | None:
        """Return the name of the entity."""
        return (
            self.entity_description.name
            if self.entity_description and isinstance(self.entity_description.name, str)
            else None
        )

    def _generate_unique_id(self) -> str | None:
        """Generate a unique ID."""
        unique_id = self.network_id
        if self.resource_id:
            unique_id = f"{unique_id}-{self.resource_id}"
        if key := self.entity_description.key:
            unique_id = f"{unique_id}-{key}"
        return unique_id


@dataclass(frozen=True)
class EeroEntityDescription(EntityDescription):
    """A class that describes Eero entities."""

    extra_attrs: dict[str, Callable] | None = None
    premium_type: bool = False
    request_refresh: bool = True
    translation_key: str | None = "all"
