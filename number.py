"""Support for Eero number entities."""

from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_EEROS,
    CONF_MISCELLANEOUS,
    CONF_NETWORKS,
    CONF_RESOURCES,
    DATA_COORDINATOR,
    DOMAIN as EERO_DOMAIN,
)
from .entity import EeroEntity, EeroEntityDescription
from .util import premium_confirmed


@dataclass(frozen=True)
class EeroNumberEntityDescription(EeroEntityDescription, NumberEntityDescription):
    """Class to describe an Eero number entity."""

    entity_category: EntityCategory | None = EntityCategory.CONFIG


NUMBER_DESCRIPTIONS: list[EeroNumberEntityDescription] = [
    EeroNumberEntityDescription(
        key="nightlight_brightness_percentage",
        name="Nightlight Brightness",
        native_unit_of_measurement=PERCENTAGE,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up an Eero number entity based on a config entry."""
    entry = hass.data[EERO_DOMAIN][config_entry.entry_id]
    coordinator = entry[DATA_COORDINATOR]
    entities: list[EeroNumberEntity] = []

    for network in coordinator.data.networks:
        if network.id in entry[CONF_NETWORKS]:
            for eero in network.eeros:
                if eero.id in entry[CONF_RESOURCES][network.id][CONF_EEROS]:
                    entities.extend(
                        EeroNumberEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=eero.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in NUMBER_DESCRIPTIONS
                        if all(
                            [
                                hasattr(eero, description.key),
                                premium_confirmed(
                                    description.premium_type, network.premium_enabled
                                ),
                            ]
                        )
                    )

    async_add_entities(entities)


class EeroNumberEntity(NumberEntity, EeroEntity):
    """Representation of an Eero number entity."""

    entity_description: EeroNumberEntityDescription

    @property
    def native_value(self) -> float | None:
        """Return the value reported by the number."""
        return getattr(self.resource, self.entity_description.key)

    def set_native_value(self, value: float) -> None:
        """Set new value."""
        setattr(self.resource, self.entity_description.key, value)

    async def async_set_native_value(self, value: float) -> None:
        """Set new value."""
        await super().async_set_native_value(value)
        if self.entity_description.request_refresh:
            await self.coordinator.async_request_refresh()
