"""Support for Eero select entities."""

from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_EEROS,
    CONF_MISCELLANEOUS,
    CONF_NETWORKS,
    CONF_RESOURCES,
    DATA_COORDINATOR,
    DOMAIN,
)
from .entity import EeroEntity, EeroEntityDescription
from .util import premium_confirmed


@dataclass(frozen=True)
class EeroSelectEntityDescription(EeroEntityDescription, SelectEntityDescription):
    """Class to describe an Eero select entity."""

    options_key: str | None = None
    entity_category: EntityCategory | None = EntityCategory.CONFIG


SELECT_DESCRIPTIONS: list[EeroSelectEntityDescription] = [
    EeroSelectEntityDescription(
        key="nightlight_mode",
        name="Nightlight Mode",
        options_key="nightlight_mode_options",
    ),
    EeroSelectEntityDescription(
        key="preferred_update_hour",
        name="Preferred Update Time",
        options_key="preferred_update_hour_options",
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up an Eero select entity based on a config entry."""
    entry = hass.data[DOMAIN][config_entry.entry_id]
    coordinator = entry[DATA_COORDINATOR]
    entities: list[EeroSelectEntity] = []

    for network in coordinator.data.networks:
        if network.id in entry[CONF_NETWORKS]:
            entities.extend(
                EeroSelectEntity(
                    coordinator=coordinator,
                    config_entry=config_entry,
                    network_id=network.id,
                    resource_id=None,
                    description=description,
                    miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                )
                for description in SELECT_DESCRIPTIONS
                if all(
                    [
                        hasattr(network, description.key),
                        premium_confirmed(
                            description.premium_type, network.premium_enabled
                        ),
                    ]
                )
            )

            for eero in network.eeros:
                if eero.id in entry[CONF_RESOURCES][network.id][CONF_EEROS]:
                    entities.extend(
                        EeroSelectEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            network_id=network.id,
                            resource_id=eero.id,
                            description=description,
                            miscellaneous=entry[CONF_MISCELLANEOUS][network.id],
                        )
                        for description in SELECT_DESCRIPTIONS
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


class EeroSelectEntity(SelectEntity, EeroEntity):
    """Representation of an Eero select entity."""

    entity_description: EeroSelectEntityDescription

    @property
    def options(self) -> list[str]:
        """Return a set of selectable options."""
        if options_key := self.entity_description.options_key:
            return getattr(self.resource, options_key)
        return []

    @property
    def current_option(self) -> str | None:
        """Return the selected entity option to represent the entity state."""
        return getattr(self.resource, self.entity_description.key)

    def select_option(self, option: str) -> None:
        """Change the selected option."""
        setattr(self.resource, self.entity_description.key, option)

    async def async_select_option(self, option: str) -> None:
        """Change the selected option."""
        await super().async_select_option(option)
        if self.entity_description.request_refresh:
            await self.coordinator.async_request_refresh()
