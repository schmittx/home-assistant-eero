"""Support for Eero image entities."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.image import ImageEntity, ImageEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import EeroDataUpdateCoordinator
from .const import (
    CONF_BACKUP_NETWORKS,
    CONF_MISCELLANEOUS,
    CONF_NETWORKS,
    CONF_RESOURCES,
    DATA_COORDINATOR,
    DOMAIN as EERO_DOMAIN,
)
from .entity import EeroEntity, EeroEntityDescription

# SSID and password, or None if the eero logo is shown instead
type QRCodeCredentials = tuple[str | None, str | None] | None


@dataclass(frozen=True, kw_only=True)
class EeroImageEntityDescription(EeroEntityDescription, ImageEntityDescription):
    """Class to describe an Eero image entity."""

    credentials_fn: Callable[[Any], QRCodeCredentials]
    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC
    ssid: str | None = None
    password: str | None = None
    state: Callable[[Any], bool] | None = None


IMAGE_DESCRIPTIONS: list[EeroImageEntityDescription] = [
    EeroImageEntityDescription(
        key="guest_network_qr_code",
        name="Guest Network QR Code",
        credentials_fn=lambda network: network.guest_network_qr_code_credentials,
    ),
    EeroImageEntityDescription(
        key="qr_code",
        name="QR Code",
        credentials_fn=lambda resource: resource.qr_code_credentials,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up an Eero image entity based on a config entry."""
    entry = hass.data[EERO_DOMAIN][config_entry.entry_id]
    coordinator = entry[DATA_COORDINATOR]
    entities: list[EeroImageEntity] = []

    for network in coordinator.data.networks:
        if network.id in entry[CONF_NETWORKS]:
            entities.extend(
                EeroImageEntity(
                    coordinator=coordinator,
                    config_entry=config_entry,
                    network_id=network.id,
                    resource_id=None,
                    description=description,
                    miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                    hass=hass,
                )
                for description in IMAGE_DESCRIPTIONS
                # Checking the instance would generate the image
                if hasattr(type(network), description.key)
            )

            for backup_network in network.backup_networks:
                if (
                    backup_network.id
                    in entry[CONF_RESOURCES][network.id][CONF_BACKUP_NETWORKS]
                ):
                    entities.extend(
                        EeroImageEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=backup_network.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                            hass=hass,
                        )
                        for description in IMAGE_DESCRIPTIONS
                        if hasattr(type(backup_network), description.key)
                    )

    async_add_entities(entities)


class EeroImageEntity(EeroEntity, ImageEntity):
    """Representation of an Eero image entity."""

    _attr_content_type = "image/png"
    entity_description: EeroImageEntityDescription

    def __init__(
        self,
        coordinator: EeroDataUpdateCoordinator,
        config_entry: ConfigEntry,
        network_id: str,
        resource_id: str | None,
        description: EeroImageEntityDescription,
        miscellaneous: dict[str, Any],
        hass: HomeAssistant,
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
        ImageEntity.__init__(self, hass)
        self._credentials: QRCodeCredentials = None
        self._image: tuple[QRCodeCredentials, bytes | None] | None = None

    @callback
    def _update_image_last_updated(self) -> None:
        """Update the timestamp if the content of the QR code changed."""
        if (resource := self.resource) is None:
            return
        credentials = self.entity_description.credentials_fn(resource)
        if self._attr_image_last_updated is None or credentials != self._credentials:
            self._credentials = credentials
            self._attr_image_last_updated = dt_util.utcnow()

    @override
    async def async_added_to_hass(self) -> None:
        """Set the initial timestamp."""
        await super().async_added_to_hass()
        self._update_image_last_updated()

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self._update_image_last_updated()
        super()._handle_coordinator_update()

    @override
    def image(self) -> bytes | None:
        """Return bytes of image.

        Generating the PNG is slow, so it is kept until the credentials change.
        """
        if (resource := self.resource) is None:
            return None
        credentials = self.entity_description.credentials_fn(resource)
        if (image := self._image) is None or image[0] != credentials:
            image = (credentials, getattr(resource, self.entity_description.key))
            self._image = image
        return image[1]
