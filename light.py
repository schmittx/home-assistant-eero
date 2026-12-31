"""Support for Eero light entities."""

from dataclasses import dataclass, field
import math
from typing import Any

from homeassistant.components.light import (
    ColorMode,
    LightEntity,
    LightEntityDescription,
    LightServiceArgument,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util.color import brightness_to_value

from .api.resources.eero import EeroDevice
from .const import (
    CONF_EEROS,
    CONF_MISCELLANEOUS,
    CONF_NETWORKS,
    CONF_RESOURCES,
    DATA_COORDINATOR,
    DOMAIN as EERO_DOMAIN,
)
from .entity import EeroEntity, EeroEntityDescription

BRIGHTNESS_SCALE = (1, 100)


@dataclass(frozen=True)
class EeroLightEntityDescription(EeroEntityDescription, LightEntityDescription):
    """Class to describe an Eero light entity."""

    entity_category: EntityCategory | None = EntityCategory.CONFIG
    color_mode: ColorMode = ColorMode.BRIGHTNESS
    supported_color_modes: set[ColorMode] = field(
        default_factory=lambda: {ColorMode.BRIGHTNESS}
    )


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up an Eero light entity based on a config entry."""
    entry = hass.data[EERO_DOMAIN][config_entry.entry_id]
    coordinator = entry[DATA_COORDINATOR]
    entities: list[EeroLightEntity] = []

    for network in coordinator.data.networks:
        if network.id in entry[CONF_NETWORKS]:
            entities.extend(
                EeroLightEntity(
                    coordinator=coordinator,
                    config_entry=config_entry,
                    network_id=network.id,
                    resource_id=eero.id,
                    description=EeroLightEntityDescription(
                        key="status_light_enabled",
                        name="Status Light",
                    ),
                    miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                )
                for eero in network.eeros
                if eero.id in entry[CONF_RESOURCES][network.id][CONF_EEROS]
            )

    async_add_entities(entities)


class EeroLightEntity(EeroEntity, LightEntity):
    """Representation of an Eero light entity."""

    entity_description: EeroLightEntityDescription

    @property
    def is_on(self) -> bool:
        """Return True if entity is on."""
        return bool(getattr(self.resource, self.entity_description.key))

    @property
    def brightness(self) -> int | None:
        """Return the brightness of this light between 0..255."""
        if isinstance(self.resource, EeroDevice):
            return (
                int(self.resource.status_light_brightness * 255 / 100)
                if self.resource.status_light_brightness
                else None
            )
        return None

    @property
    def color_mode(self) -> str:
        """Return the color mode of the light."""
        return self.entity_description.color_mode

    @property
    def supported_color_modes(self) -> set[ColorMode] | None:
        """Flag supported color modes."""
        return self.entity_description.supported_color_modes

    def turn_on(self, **kwargs: Any) -> None:
        """Turn the entity on."""
        if isinstance(self.resource, EeroDevice):
            if LightServiceArgument.BRIGHTNESS in kwargs:
                brightness = math.ceil(
                    brightness_to_value(
                        BRIGHTNESS_SCALE, kwargs[LightServiceArgument.BRIGHTNESS]
                    )
                )
                self.resource.set_status_light_brightness(value=brightness)
            else:
                self.resource.set_status_light_on()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the entity on."""
        await super().async_turn_on(**kwargs)
        if self.entity_description.request_refresh:
            await self.coordinator.async_request_refresh()

    def turn_off(self, **kwargs: Any) -> None:
        """Turn the entity off."""
        if isinstance(self.resource, EeroDevice):
            self.resource.set_status_light_off()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the entity off."""
        await super().async_turn_off(**kwargs)
        if self.entity_description.request_refresh:
            await self.coordinator.async_request_refresh()
