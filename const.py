"""Constants used by the Eero integration."""

from enum import IntEnum, StrEnum

from .api.const import Activity


class ConsiderHome(IntEnum):
    """Consider home."""

    DEFAULT = 0
    MAX = 30
    MIN = 0
    STEP = 1


class Model(StrEnum):
    """Model."""

    BACKUP_NETWORK = "Backup Network"
    CLIENT = "Client"
    CLIENT_WIRED = "Client (Wired)"
    CLIENT_WIRELESS = "Client (Wireless)"
    EERO = "eero"
    NETWORK = "Network"
    PROFILE = "Profile"


class ScanInterval(IntEnum):
    """Scan interval."""

    DEFAULT = 120
    MAX = 600
    MIN = 30
    STEP = 30


class PingCount(IntEnum):
    """Ping count."""

    DEFAULT = 3
    MAX = 10
    MIN = 1
    STEP = 1


class PingInterval(IntEnum):
    """Ping interval."""

    DEFAULT = 30
    MAX = 300
    MIN = 10
    STEP = 5


class Timeout(IntEnum):
    """Timeout."""

    DEFAULT = 30
    MAX = 60
    MIN = 10
    STEP = 5


ACTIVITIES_DEFAULT = [
    Activity.DATA_USAGE_WEEK,
]
ACTIVITIES_PREMIUM = [
    Activity.ADBLOCK_DAY,
    Activity.ADBLOCK_WEEK,
    Activity.ADBLOCK_MONTH,
    Activity.DATA_USAGE_DAY,
    Activity.DATA_USAGE_WEEK,
    Activity.DATA_USAGE_MONTH,
    Activity.INSPECTED_DAY,
    Activity.INSPECTED_WEEK,
    Activity.INSPECTED_MONTH,
    Activity.BLOCKED_DAY,
    Activity.BLOCKED_WEEK,
    Activity.BLOCKED_MONTH,
]

ACTIVITIES_DATA_USAGE_DEFAULT = [
    Activity.DATA_USAGE_WEEK,
]
ACTIVITIES_DATA_USAGE_PREMIUM = [
    Activity.DATA_USAGE_DAY,
    Activity.DATA_USAGE_WEEK,
    Activity.DATA_USAGE_MONTH,
]

ATTR_BAND = "band"
ATTR_BANDWIDTH_RECEIVE = "bandwidth_receive"
ATTR_BANDWIDTH_TRANSMIT = "bandwidth_transmit"
ATTR_BLOCKED_APPS = "blocked_apps"
ATTR_CHANNEL = "channel"
ATTR_TARGET_NETWORK = "target_network"
ATTR_TARGET_PROFILE = "target_profile"

CONF_ACTIVITY = "activity"
CONF_ACTIVITY_CLIENTS = "clients"
CONF_ACTIVITY_EEROS = "eeros"
CONF_ACTIVITY_NETWORK = "network"
CONF_ACTIVITY_PROFILES = "profiles"
CONF_AMAZON_CALLBACK = "amazon_callback"
CONF_BACKUP_NETWORKS = "backup_networks"
CONF_CLIENTS = "clients"
CONF_CODE = "code"
CONF_CONSIDER_HOME = "consider_home"
CONF_EEROS = "eeros"
CONF_FILTER_EXCLUDE = "exclude"
CONF_FILTER_INCLUDE = "include"
CONF_LOGIN = "login"
CONF_NAME = "name"
CONF_NETWORKS = "networks"
CONF_PING_COUNT = "ping_count"
CONF_PING_INTERVAL = "ping_interval"
CONF_PROFILES = "profiles"
CONF_USER_TOKEN = "user_token"
CONF_WIRED_CLIENTS = "wired_clients"
CONF_WIRED_CLIENTS_FILTER = "wired_clients_filter"
CONF_WIRELESS_CLIENTS = "wireless_clients"
CONF_WIRELESS_CLIENTS_FILTER = "wireless_clients_filter"

DATA_API = "api"
DATA_PING_COORDINATORS = "ping_coordinators"
DATA_COORDINATOR = "coordinator"
DATA_UPDATE_LISTENER = "update_listener"

DOMAIN = "eero"

MANUFACTURER = "eero"

RELEASE_URL = (
    "https://support.eero.com/hc/en-us/articles/209636523-eero-Software-Release-Notes"
)

SERVICE_SET_BLOCKED_APPS = "set_blocked_apps"

CONF_MISCELLANEOUS = "miscellaneous"
CONF_PREFIX_NETWORK_NAME = "prefix_network_name"
CONF_RESOURCES = "resources"
CONF_SAVE_RESPONSES = "save_responses"
CONF_SHOW_EERO_LOGO = "show_eero_logo"
CONF_SUFFIX_CONNECTION_TYPE = "suffix_connection_type"
CONF_TIMEOUT = "timeout"

VALUES_CLIENTS_FILTER = [CONF_FILTER_EXCLUDE, CONF_FILTER_INCLUDE]

DEFAULT_CONSIDER_HOME: int = 0
DEFAULT_PREFIX_NETWORK_NAME: bool = True
DEFAULT_SAVE_LOCATION: str = f"/config/custom_components/{DOMAIN}/api/responses"
DEFAULT_SAVE_RESPONSES: bool = False
DEFAULT_SHOW_EERO_LOGO: bool = False
DEFAULT_SUFFIX_CONNECTION_TYPE: bool = True
DEFAULT_WIRED_CLIENTS_FILTER: str = CONF_FILTER_INCLUDE
DEFAULT_WIRELESS_CLIENTS_FILTER: str = CONF_FILTER_INCLUDE
