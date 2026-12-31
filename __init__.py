"""The Eero integration."""

from asyncio import timeout
from datetime import timedelta
import logging

import probatio

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME, CONF_SCAN_INTERVAL, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import EeroAPI, EeroException, EeroUpdateConfig
from .api.const import SUPPORTED_APPS
from .api.resources.account import EeroAccount
from .config_flow import EeroConfigFlow
from .const import (
    ACTIVITIES_PREMIUM,
    ATTR_BLOCKED_APPS,
    ATTR_TARGET_NETWORK,
    ATTR_TARGET_PROFILE,
    CONF_ACTIVITY,
    CONF_ACTIVITY_CLIENTS,
    CONF_ACTIVITY_EEROS,
    CONF_ACTIVITY_NETWORK,
    CONF_ACTIVITY_PROFILES,
    CONF_BACKUP_NETWORKS,
    CONF_CONSIDER_HOME,
    CONF_EEROS,
    CONF_FILTER_EXCLUDE,
    CONF_FILTER_INCLUDE,
    CONF_MISCELLANEOUS,
    CONF_NETWORKS,
    CONF_PREFIX_NETWORK_NAME,
    CONF_PROFILES,
    CONF_RESOURCES,
    CONF_SAVE_RESPONSES,
    CONF_SHOW_EERO_LOGO,
    CONF_SUFFIX_CONNECTION_TYPE,
    CONF_TIMEOUT,
    CONF_USER_TOKEN,
    CONF_WIRED_CLIENTS,
    CONF_WIRED_CLIENTS_FILTER,
    CONF_WIRELESS_CLIENTS,
    CONF_WIRELESS_CLIENTS_FILTER,
    DATA_API,
    DATA_COORDINATOR,
    DATA_UPDATE_LISTENER,
    DEFAULT_CONSIDER_HOME,
    DEFAULT_PREFIX_NETWORK_NAME,
    DEFAULT_SAVE_LOCATION,
    DEFAULT_SAVE_RESPONSES,
    DEFAULT_SHOW_EERO_LOGO,
    DEFAULT_SUFFIX_CONNECTION_TYPE,
    DEFAULT_WIRED_CLIENTS_FILTER,
    DEFAULT_WIRELESS_CLIENTS_FILTER,
    DOMAIN,
    MANUFACTURER,
    SERVICE_SET_BLOCKED_APPS,
    Model,
    ScanInterval,
    Timeout,
)
from .util import generate_device_identifier

SET_BLOCKED_APPS_SCHEMA = probatio.Schema(
    {
        probatio.Required(ATTR_BLOCKED_APPS): probatio.All(
            probatio.EnsureList(), [probatio.In(SUPPORTED_APPS.keys())]
        ),
        probatio.Optional(ATTR_TARGET_PROFILE, default=[]): probatio.All(
            probatio.EnsureList(), [probatio.Any(cv.positive_int, cv.string)]
        ),
        probatio.Optional(ATTR_TARGET_NETWORK, default=[]): probatio.All(
            probatio.EnsureList(), [probatio.Any(cv.positive_int, cv.string)]
        ),
    }
)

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

RENAMED_SENSOR_KEYS = {
    "gateway_ip": "gateway_ip_address",
    "ip": "ip_address",
    "public_ip": "public_ip_address",
    "wan_router_ip": "wan_router_ip_address",
}

_LOGGER = logging.getLogger(__name__)


async def async_migrate_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Migrate old entry."""
    if config_entry.version > EeroConfigFlow.VERSION:
        return False

    _LOGGER.info(
        "Migrating configuration from version: %s.%s",
        config_entry.version,
        config_entry.minor_version,
    )

    if config_entry.version < EeroConfigFlow.VERSION:
        data = dict(config_entry.data)
        _LOGGER.debug("Initial data:\n%s", data)

        options = dict(config_entry.options)
        _LOGGER.debug("Initial options:\n%s", options)

        if config_entry.version <= 1:
            resources = {}
            for network_id in options.get(CONF_NETWORKS, data.get(CONF_NETWORKS, [])):
                _LOGGER.info("Migrating resources for network: %s", network_id)
                resources[network_id] = {
                    CONF_BACKUP_NETWORKS: [],
                    CONF_EEROS: [],
                    CONF_PROFILES: [],
                    CONF_WIRED_CLIENTS: [],
                    CONF_WIRED_CLIENTS_FILTER: DEFAULT_WIRED_CLIENTS_FILTER,
                    CONF_WIRELESS_CLIENTS: [],
                    CONF_WIRELESS_CLIENTS_FILTER: DEFAULT_WIRELESS_CLIENTS_FILTER,
                }

            device_registry = dr.async_get(hass)
            for conf in [
                CONF_BACKUP_NETWORKS,
                CONF_EEROS,
                CONF_PROFILES,
                CONF_WIRED_CLIENTS,
                CONF_WIRELESS_CLIENTS,
            ]:
                for device_entry in dr.async_entries_for_config_entry(
                    device_registry, config_entry.entry_id
                ):
                    if network_device_id := device_entry.via_device_id:
                        network_id = list(
                            device_registry.async_get(network_device_id).identifiers
                        )[0][1]
                        network_name = device_registry.async_get(network_device_id).name
                        resource_id = list(device_entry.identifiers)[0][1]
                        if any(
                            [
                                resource_id in options.get(conf, data.get(conf, [])),
                                resource_id
                                in data.get(CONF_RESOURCES, {})
                                .get(network_id, {})
                                .get(conf, []),
                                resource_id
                                in options.get(CONF_RESOURCES, {})
                                .get(network_id, {})
                                .get(conf, []),
                            ]
                        ):
                            _LOGGER.info(
                                "Migrating resource: %s in network: %s\n- Name: %s\n- Type: %s\n- Network: %s",
                                resource_id,
                                network_id,
                                device_entry.name,
                                device_entry.model,
                                network_name,
                            )
                            resources[network_id][conf].append(resource_id)
                            if device_entry.model == Model.CLIENT and conf in (
                                CONF_WIRED_CLIENTS,
                                CONF_WIRELESS_CLIENTS,
                            ):
                                device_registry.async_update_device(
                                    device_entry.id,
                                    model=Model.CLIENT_WIRELESS
                                    if conf == CONF_WIRELESS_CLIENTS
                                    else Model.CLIENT_WIRED,
                                )

            data[CONF_RESOURCES] = resources
            options[CONF_RESOURCES] = resources

        if config_entry.version <= 2:
            miscellaneous = {}
            for network_id in options.get(CONF_NETWORKS, data.get(CONF_NETWORKS, [])):
                _LOGGER.info(
                    "Migrating miscellaneous options for network: %s", network_id
                )
                miscellaneous[network_id] = {
                    CONF_CONSIDER_HOME: options.get(
                        CONF_CONSIDER_HOME,
                        data.get(CONF_CONSIDER_HOME, DEFAULT_CONSIDER_HOME),
                    ),
                    CONF_PREFIX_NETWORK_NAME: options.get(
                        CONF_PREFIX_NETWORK_NAME,
                        data.get(CONF_PREFIX_NETWORK_NAME, DEFAULT_PREFIX_NETWORK_NAME),
                    ),
                    CONF_SUFFIX_CONNECTION_TYPE: options.get(
                        CONF_SUFFIX_CONNECTION_TYPE,
                        data.get(
                            CONF_SUFFIX_CONNECTION_TYPE, DEFAULT_SUFFIX_CONNECTION_TYPE
                        ),
                    ),
                    CONF_SHOW_EERO_LOGO: options.get(
                        CONF_SHOW_EERO_LOGO,
                        data.get(CONF_SHOW_EERO_LOGO, DEFAULT_SHOW_EERO_LOGO),
                    ),
                }

            data[CONF_MISCELLANEOUS] = miscellaneous
            options[CONF_MISCELLANEOUS] = miscellaneous

        _LOGGER.debug("Migrated data:\n%s", data)
        _LOGGER.debug("Migrated options:\n%s", options)

        hass.config_entries.async_update_entry(
            entry=config_entry,
            data=data,
            options=options,
            version=EeroConfigFlow.VERSION,
            minor_version=EeroConfigFlow.MINOR_VERSION,
        )

    _LOGGER.info(
        "Successfully migrated configuration to version: %s.%s",
        config_entry.version,
        config_entry.minor_version,
    )

    return True


async def async_setup_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Set up a config entry."""
    data = config_entry.data
    options = config_entry.options

    @callback
    def _migrate_unique_id(entity_entry: er.RegistryEntry) -> dict[str, str] | None:
        prefix, _, key = entity_entry.unique_id.rpartition("-")
        if entity_entry.domain == Platform.SENSOR and (
            new_key := RENAMED_SENSOR_KEYS.get(key)
        ):
            return {"new_unique_id": f"{prefix}-{new_key}"}
        return None

    await er.async_migrate_entries(hass, config_entry.entry_id, _migrate_unique_id)

    conf_networks = options.get(CONF_NETWORKS, data.get(CONF_NETWORKS, []))
    conf_resources = options.get(CONF_RESOURCES, data.get(CONF_RESOURCES, {}))
    conf_activity = options.get(CONF_ACTIVITY, data.get(CONF_ACTIVITY, {}))
    conf_miscellaneous = options.get(
        CONF_MISCELLANEOUS, data.get(CONF_MISCELLANEOUS, {})
    )
    conf_save_responses = options.get(
        CONF_SAVE_RESPONSES, data.get(CONF_SAVE_RESPONSES, DEFAULT_SAVE_RESPONSES)
    )
    conf_scan_interval = options.get(
        CONF_SCAN_INTERVAL, data.get(CONF_SCAN_INTERVAL, ScanInterval.DEFAULT)
    )
    conf_timeout = options.get(CONF_TIMEOUT, data.get(CONF_TIMEOUT, Timeout.DEFAULT))

    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)

    for device_entry in dr.async_entries_for_config_entry(
        device_registry, config_entry.entry_id
    ):
        _LOGGER.debug(
            "Checking entries for device: %s - %s",
            device_entry.name,
            device_entry.model,
        )
        for network_id, resources in conf_resources.items():
            conf_identifiers = [
                generate_device_identifier(resource_id)
                for resource_id in [network_id]
                + resources[CONF_BACKUP_NETWORKS]
                + resources[CONF_EEROS]
                + resources[CONF_PROFILES]
            ]
            conf_wired_client_identifiers = [
                generate_device_identifier(resource_id)
                for resource_id in resources[CONF_WIRED_CLIENTS]
            ]
            conf_wireless_client_identifiers = [
                generate_device_identifier(resource_id)
                for resource_id in resources[CONF_WIRELESS_CLIENTS]
            ]

            if any(
                [
                    all(
                        [
                            device_entry.model
                            not in [Model.CLIENT_WIRED, Model.CLIENT_WIRELESS],
                            all(
                                bool(identifier not in conf_identifiers)
                                for identifier in device_entry.identifiers
                            ),
                        ]
                    ),
                    all(
                        [
                            device_entry.model == Model.CLIENT_WIRED,
                            all(
                                bool(identifier in conf_wired_client_identifiers)
                                for identifier in device_entry.identifiers
                            ),
                            resources[CONF_WIRED_CLIENTS_FILTER] == CONF_FILTER_EXCLUDE,
                        ]
                    ),
                    all(
                        [
                            device_entry.model == Model.CLIENT_WIRED,
                            all(
                                bool(identifier not in conf_wired_client_identifiers)
                                for identifier in device_entry.identifiers
                            ),
                            resources[CONF_WIRED_CLIENTS_FILTER] == CONF_FILTER_INCLUDE,
                        ]
                    ),
                    all(
                        [
                            device_entry.model == Model.CLIENT_WIRELESS,
                            all(
                                bool(identifier in conf_wireless_client_identifiers)
                                for identifier in device_entry.identifiers
                            ),
                            resources[CONF_WIRELESS_CLIENTS_FILTER]
                            == CONF_FILTER_EXCLUDE,
                        ]
                    ),
                    all(
                        [
                            device_entry.model == Model.CLIENT_WIRELESS,
                            all(
                                bool(identifier not in conf_wireless_client_identifiers)
                                for identifier in device_entry.identifiers
                            ),
                            resources[CONF_WIRELESS_CLIENTS_FILTER]
                            == CONF_FILTER_INCLUDE,
                        ]
                    ),
                ]
            ):
                _LOGGER.debug(
                    "Removing device entry: %s - %s",
                    device_entry.name,
                    device_entry.model,
                )
                device_registry.async_remove_device(device_entry.id)
            else:
                for entity_entry in er.async_entries_for_device(
                    entity_registry, device_entry.id
                ):
                    unique_id = entity_entry.unique_id.split("-")
                    activity = conf_activity.get(unique_id[0], {})
                    if all(
                        [
                            unique_id[-1] in ACTIVITIES_PREMIUM,
                            any(
                                [
                                    device_entry.model == Model.NETWORK
                                    and unique_id[-1]
                                    not in activity.get(CONF_ACTIVITY_NETWORK, []),
                                    MANUFACTURER in device_entry.model
                                    and unique_id[-1]
                                    not in activity.get(CONF_ACTIVITY_EEROS, []),
                                    device_entry.model == Model.PROFILE
                                    and unique_id[-1]
                                    not in activity.get(CONF_ACTIVITY_PROFILES, []),
                                    device_entry.model
                                    in [Model.CLIENT_WIRED, Model.CLIENT_WIRELESS]
                                    and unique_id[-1]
                                    not in activity.get(CONF_ACTIVITY_CLIENTS, []),
                                ]
                            ),
                        ]
                    ):
                        _LOGGER.debug(
                            "Removing entity: %s from device entry: %s - %s",
                            entity_entry.name,
                            device_entry.name,
                            device_entry.model,
                        )
                        entity_registry.async_remove(entity_entry.entity_id)

    api = EeroAPI(
        save_location=DEFAULT_SAVE_LOCATION if conf_save_responses else None,
        show_eero_logo={
            network_id: miscellaneous[CONF_SHOW_EERO_LOGO]
            for network_id, miscellaneous in conf_miscellaneous.items()
        },
        user_token=data[CONF_USER_TOKEN],
    )
    await api.generate_default_qr_code()

    conf_update = {}
    for network_id, resources in conf_resources.items():
        conf_update[network_id] = EeroUpdateConfig(
            activity=conf_activity[network_id],
            profiles=resources[CONF_PROFILES],
            get_backup_access_points=bool(resources[CONF_BACKUP_NETWORKS]),
            get_devices=any(
                [
                    resources[CONF_WIRED_CLIENTS_FILTER] == CONF_FILTER_EXCLUDE,
                    all(
                        [
                            resources[CONF_WIRED_CLIENTS_FILTER] == CONF_FILTER_INCLUDE,
                            bool(resources[CONF_WIRED_CLIENTS]),
                        ]
                    ),
                    resources[CONF_WIRELESS_CLIENTS_FILTER] == CONF_FILTER_EXCLUDE,
                    all(
                        [
                            resources[CONF_WIRELESS_CLIENTS_FILTER]
                            == CONF_FILTER_INCLUDE,
                            bool(resources[CONF_WIRELESS_CLIENTS]),
                        ]
                    ),
                ]
            ),
            get_release_notes=True,
        )

    async def async_update_data() -> EeroAccount:
        """Fetch data from API endpoint.

        This is the place to pre-process the data to lookup tables
        so entities can quickly look up their data.
        """
        try:
            async with timeout(conf_timeout):
                account = await hass.async_add_executor_job(api.update, conf_update)
        except EeroException as error:
            raise UpdateFailed("Error communicating with API") from error
        # The API may return its initial empty account after swallowing an error.
        if account is None or (conf_networks and not account.networks):
            raise UpdateFailed("Eero network data is not ready")
        return account

    coordinator = DataUpdateCoordinator(
        hass=hass,
        config_entry=config_entry,
        logger=_LOGGER,
        name=f"Eero ({data[CONF_NAME]})",
        update_method=async_update_data,
        update_interval=timedelta(seconds=conf_scan_interval),
    )
    await coordinator.async_config_entry_first_refresh()

    for network in coordinator.data.networks:
        if conf_miscellaneous_network := conf_miscellaneous.get(network.id):
            conf_consider_home = conf_miscellaneous_network[CONF_CONSIDER_HOME]
            if conf_consider_home and timedelta(
                minutes=conf_consider_home
            ) <= timedelta(seconds=conf_scan_interval):
                _LOGGER.info(
                    "For network: %s - Consider home interval, %s minute(s), should be set larger than polling interval, %s seconds, otherwise it has no functionality",
                    network.name_unique,
                    int(conf_consider_home),
                    int(conf_scan_interval),
                )

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][config_entry.entry_id] = {
        CONF_ACTIVITY: conf_activity,
        CONF_MISCELLANEOUS: conf_miscellaneous,
        CONF_NETWORKS: conf_networks,
        CONF_RESOURCES: conf_resources,
        DATA_API: api,
        DATA_COORDINATOR: coordinator,
        DATA_UPDATE_LISTENER: config_entry.add_update_listener(async_update_listener),
    }

    async def async_set_blocked_apps(service):
        blocked_apps = service.data[ATTR_BLOCKED_APPS]
        for profile in _validate_profile(
            target_profile=service.data[ATTR_TARGET_PROFILE],
            target_network=service.data[ATTR_TARGET_NETWORK],
        ):
            await hass.async_add_executor_job(
                profile.set_blocked_applications, blocked_apps
            )
        await coordinator.async_request_refresh()

    def _validate_network(target_network: str):
        return [
            network
            for network in coordinator.data.networks
            if any(
                [
                    not target_network,
                    network.id in target_network,
                    network.name in target_network,
                ]
            )
        ]

    def _validate_profile(target_profile: str, target_network: str):
        validated_profile = []
        for network in _validate_network(target_network=target_network):
            validated_profile.extend(
                profile
                for profile in network.profiles
                if any(
                    [
                        not target_profile,
                        profile.id in target_profile,
                        profile.name in target_profile,
                    ]
                )
            )
        return validated_profile

    if [
        profile
        for resources in conf_resources.values()
        for profile in resources[CONF_PROFILES]
    ]:
        hass.services.async_register(
            DOMAIN,
            SERVICE_SET_BLOCKED_APPS,
            async_set_blocked_apps,
            schema=SET_BLOCKED_APPS_SCHEMA,
        )

    for network in coordinator.data.networks:
        if network.id in conf_networks:
            device_registry.async_get_or_create(
                config_entry_id=config_entry.entry_id,
                identifiers={generate_device_identifier(network.id)},
                manufacturer=MANUFACTURER,
                name=network.name,
                model=Model.NETWORK,
            )

    await hass.config_entries.async_forward_entry_setups(config_entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(
        config_entry, PLATFORMS
    )
    if unload_ok:
        hass.data[DOMAIN][config_entry.entry_id][DATA_UPDATE_LISTENER]()
        hass.data[DOMAIN].pop(config_entry.entry_id)

    return unload_ok


async def async_update_listener(hass: HomeAssistant, config_entry: ConfigEntry) -> None:
    """Handle options update."""
    await hass.config_entries.async_reload(config_entry.entry_id)


class EeroDataUpdateCoordinator(DataUpdateCoordinator[EeroAccount]):
    """Class to manage fetching data from single endpoint."""

    async def _async_update_data(self) -> EeroAccount:
        """Fetch the latest data from the source."""
        if self.update_method is None:
            raise NotImplementedError("Update method not implemented")
        return await self.update_method()
