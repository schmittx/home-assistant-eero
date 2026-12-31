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
        self._last_seen: tuple[type[EeroResource], dict[str, Any]] | None = None
        self._find_resource()

    @property
    def network(self) -> EeroNetwork | None:
        """Return this entity's network from the latest update."""
        index = self.coordinator.data.resource_index
        return index.get(self.network_id, (None, {}))[0]

    def _find_resource(self) -> EeroResource | None:
        """Return this entity's resource from the latest update, or None if gone.

        A resource found is remembered by its class and its own data, which
        keeps no update in memory, so it can be rebuilt if it leaves the list.
        """
        index = self.coordinator.data.resource_index
        network, resources = index.get(self.network_id, (None, {}))
        if network is None or not self.resource_id:
            resource = network
        else:
            resource = resources.get(self.resource_id)
        if resource is not None:
            self._last_seen = (type(resource), resource.data)
        return resource

    @property
    def resource(self) -> EeroResource | None:
        """Return this entity's resource.

        A resource that leaves the API response (a client eero no longer lists,
        or one whose private MAC address rotated) is rebuilt from its last known
        data on the current network, so the properties Home Assistant reads
        while the entity is unavailable (such as a sensor's unit) still resolve.
        """
        if (resource := self._find_resource()) is not None:
            return resource
        if self._last_seen is None or (network := self.network) is None:
            return None
        resource_class, data = self._last_seen
        return resource_class(network.api, network, data)

    @property
    def available(self) -> bool:
        """Return True if the last update succeeded and still lists the resource."""
        return super().available and self._find_resource() is not None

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
