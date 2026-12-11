"""Eero API."""

from enum import StrEnum
from pathlib import Path


class Activity(StrEnum):
    """Activity."""

    ADBLOCK_DAY = "adblock_day"
    ADBLOCK_WEEK = "adblock_week"
    ADBLOCK_MONTH = "adblock_month"

    BLOCKED_DAY = "blocked_day"
    BLOCKED_WEEK = "blocked_week"
    BLOCKED_MONTH = "blocked_month"

    DATA_USAGE_DAY = "data_usage_day"
    DATA_USAGE_WEEK = "data_usage_week"
    DATA_USAGE_MONTH = "data_usage_month"

    INSPECTED_DAY = "inspected_day"
    INSPECTED_WEEK = "inspected_week"
    INSPECTED_MONTH = "inspected_month"


API_ENDPOINT = "https://api-user.e2ro.com"


class Cadence(StrEnum):
    """Cadence."""

    DAILY = "daily"
    HOURLY = "hourly"


class DeviceCategory(StrEnum):
    """Device category."""

    COMPUTERS_PERSONAL = "computers_personal"
    ENTERTAINMENT = "entertainment"
    HOME = "home"
    OTHER = "other"


class DeviceType(StrEnum):
    """Device type."""

    AIR_CONDITIONER = "air_conditioner"
    AIR_PURIFIER = "air_purifier"
    ALARM_SYSTEM = "alarm_system"
    AUDIO = "audio"
    BED = "bed"
    CABLE_BOX = "cable_box"
    CAR = "car"
    COFFEE_MAKER = "coffee_maker"
    DESKTOP_COMPUTER = "desktop_computer"
    DIGITAL_ASSISTANT = "digital_assistant"
    DOOR_BELL = "door_bell"
    DOOR_LOCK = "door_lock"
    E_READER = "e_reader"
    EXERCISE_BIKE = "exercise_bike"
    FAN = "fan"
    GAME_CONSOLE = "game_console"
    GARAGE_DOOR = "garage_door"
    GENERIC = "generic"
    HARD_DRIVE = "hard_drive"
    HUB = "hub"
    LAPTOP_COMPUTER = "laptop_computer"
    LIGHT = "light"
    MEDIA_STREAMER = "media_streamer"
    NETWORK_EQUIPMENT = "network_equipment"
    OVEN = "oven"
    PET_DEVICE = "pet_device"
    PHONE = "phone"
    PLUG = "plug"
    PRINTER = "printer"
    REFRIGERATOR = "refrigerator"
    REMOTE = "remote"
    SCALE = "scale"
    SECURITY_CAMERA = "security_camera"
    SMOKE_DETECTOR = "smoke_detector"
    SPRINKLER = "sprinkler"
    TABLET = "tablet"
    TELEVISION = "television"
    THERMOSTAT = "thermostat"
    TOASTER = "toaster"
    VACUUM = "vacuum"
    WASHER_DRYER = "washer_dryer"
    WATCH = "watch"


DEVICE_CATEGORY_TYPE_MAP = {
    DeviceType.DESKTOP_COMPUTER: DeviceCategory.COMPUTERS_PERSONAL,
    DeviceType.E_READER: DeviceCategory.COMPUTERS_PERSONAL,
    DeviceType.HARD_DRIVE: DeviceCategory.COMPUTERS_PERSONAL,
    DeviceType.LAPTOP_COMPUTER: DeviceCategory.COMPUTERS_PERSONAL,
    DeviceType.PHONE: DeviceCategory.COMPUTERS_PERSONAL,
    DeviceType.PRINTER: DeviceCategory.COMPUTERS_PERSONAL,
    DeviceType.TABLET: DeviceCategory.COMPUTERS_PERSONAL,
    DeviceType.WATCH: DeviceCategory.COMPUTERS_PERSONAL,
    DeviceType.AUDIO: DeviceCategory.ENTERTAINMENT,
    DeviceType.CABLE_BOX: DeviceCategory.ENTERTAINMENT,
    DeviceType.GAME_CONSOLE: DeviceCategory.ENTERTAINMENT,
    DeviceType.MEDIA_STREAMER: DeviceCategory.ENTERTAINMENT,
    DeviceType.REMOTE: DeviceCategory.ENTERTAINMENT,
    DeviceType.TELEVISION: DeviceCategory.ENTERTAINMENT,
    DeviceType.AIR_CONDITIONER: DeviceCategory.HOME,
    DeviceType.AIR_PURIFIER: DeviceCategory.HOME,
    DeviceType.ALARM_SYSTEM: DeviceCategory.HOME,
    DeviceType.BED: DeviceCategory.HOME,
    DeviceType.CAR: DeviceCategory.HOME,
    DeviceType.COFFEE_MAKER: DeviceCategory.HOME,
    DeviceType.DIGITAL_ASSISTANT: DeviceCategory.HOME,
    DeviceType.DOOR_BELL: DeviceCategory.HOME,
    DeviceType.DOOR_LOCK: DeviceCategory.HOME,
    DeviceType.EXERCISE_BIKE: DeviceCategory.HOME,
    DeviceType.FAN: DeviceCategory.HOME,
    DeviceType.GARAGE_DOOR: DeviceCategory.HOME,
    DeviceType.HUB: DeviceCategory.HOME,
    DeviceType.LIGHT: DeviceCategory.HOME,
    DeviceType.OVEN: DeviceCategory.HOME,
    DeviceType.PET_DEVICE: DeviceCategory.HOME,
    DeviceType.PLUG: DeviceCategory.HOME,
    DeviceType.REFRIGERATOR: DeviceCategory.HOME,
    DeviceType.SCALE: DeviceCategory.HOME,
    DeviceType.SECURITY_CAMERA: DeviceCategory.HOME,
    DeviceType.SMOKE_DETECTOR: DeviceCategory.HOME,
    DeviceType.SPRINKLER: DeviceCategory.HOME,
    DeviceType.THERMOSTAT: DeviceCategory.HOME,
    DeviceType.TOASTER: DeviceCategory.HOME,
    DeviceType.VACUUM: DeviceCategory.HOME,
    DeviceType.WASHER_DRYER: DeviceCategory.HOME,
    DeviceType.NETWORK_EQUIPMENT: DeviceCategory.OTHER,
    DeviceType.GENERIC: DeviceCategory.OTHER,
}

EERO_LOGO_ICON = Path(__file__).parent / "images" / "logo_icon_white_background.png"


class InsightType(StrEnum):
    """Insight type."""

    ADBLOCK = "adblock"
    BLOCKED = "blocked"
    INSPECTED = "inspected"


MODEL_BEACON = "eero Beacon"


class Period(StrEnum):
    """Period."""

    DAY = "day"
    MONTH = "month"
    WEEK = "week"


RESOURCE_MAP = {"clients": "devices"}


class State(StrEnum):
    """State."""

    ACTIVE = "active"
    AMBIENT = "ambient"
    DISABLED = "disabled"
    ENABLED = "enabled"
    FAILURE = "failure"
    NETWORK = "network"
    PROFILE = "profile"
    SCHEDULE = "schedule"
    TRIALING = "trialing"


URL_ACCOUNT = "/2.2/account"


ACTIVITY_MAP = {
    Activity.ADBLOCK_DAY: [
        "{}/insights",
        InsightType.ADBLOCK,
        Period.DAY,
    ],
    Activity.ADBLOCK_MONTH: [
        "{}/insights",
        InsightType.ADBLOCK,
        Period.MONTH,
    ],
    Activity.ADBLOCK_WEEK: [
        "{}/insights",
        InsightType.ADBLOCK,
        Period.WEEK,
    ],
    Activity.BLOCKED_DAY: [
        "{}/insights",
        InsightType.BLOCKED,
        Period.DAY,
    ],
    Activity.BLOCKED_MONTH: [
        "{}/insights",
        InsightType.BLOCKED,
        Period.MONTH,
    ],
    Activity.BLOCKED_WEEK: [
        "{}/insights",
        InsightType.BLOCKED,
        Period.WEEK,
    ],
    Activity.DATA_USAGE_DAY: [
        "{}/data_usage",
        None,
        Period.DAY,
    ],
    Activity.DATA_USAGE_MONTH: [
        "{}/data_usage",
        None,
        Period.MONTH,
    ],
    Activity.DATA_USAGE_WEEK: [
        "{}/data_usage",
        None,
        Period.WEEK,
    ],
    Activity.INSPECTED_DAY: [
        "{}/insights",
        InsightType.INSPECTED,
        Period.DAY,
    ],
    Activity.INSPECTED_MONTH: [
        "{}/insights",
        InsightType.INSPECTED,
        Period.MONTH,
    ],
    Activity.INSPECTED_WEEK: [
        "{}/insights",
        InsightType.INSPECTED,
        Period.WEEK,
    ],
}

PREFERRED_UPDATE_HOUR_MAP = {
    "12am_1am": 0,
    "1am_2am": 1,
    "2am_3am": 2,
    "3am_4am": 3,
    "4am_5am": 4,
    "5am_6am": 5,
    "6am_7am": 6,
    "7am_8am": 7,
    "8am_9am": 8,
    "9am_10am": 9,
    "10am_11am": 10,
    "11am_12pm": 11,
    "12pm_1pm": 12,
    "1pm_2pm": 13,
    "2pm_3pm": 14,
    "3pm_4pm": 15,
    "4pm_5pm": 16,
    "5pm_6pm": 17,
    "6pm_7pm": 18,
    "7pm_8pm": 19,
    "8pm_9pm": 20,
    "9pm_10pm": 21,
    "10pm_11pm": 22,
    "11pm_12am": 23,
}


class AppCategory(StrEnum):
    """App category."""

    ADULT = "adult"
    CHAT_MESSAGING = "chat_messaging"
    GAMES = "games"
    SHOPPING = "shopping"
    SOCIAL_MEDIA = "social_media"
    STREAMING = "streaming"


SUPPORTED_APPS = {
    "activision_blizzard": [AppCategory.GAMES],
    "alibaba": [AppCategory.SHOPPING],
    "amazon": [AppCategory.SHOPPING],
    "amazon_video": [AppCategory.STREAMING],
    "apple": [AppCategory.SHOPPING],
    "apple_itunes": [AppCategory.SHOPPING],
    "audible": [AppCategory.STREAMING],
    "badoo": [AppCategory.ADULT],
    "blizzard": [AppCategory.GAMES],
    "bytedance": [AppCategory.SOCIAL_MEDIA],
    "cbs": [AppCategory.STREAMING],
    "clash_of_clans": [AppCategory.GAMES],
    "clash_royale": [AppCategory.GAMES],
    "costco": [AppCategory.SHOPPING],
    "craigslist": [AppCategory.ADULT, AppCategory.SHOPPING],
    "discord": [AppCategory.CHAT_MESSAGING],
    "disney": [AppCategory.SHOPPING, AppCategory.STREAMING],
    "disney_plus": [AppCategory.STREAMING],
    "disqus": [AppCategory.CHAT_MESSAGING, AppCategory.SOCIAL_MEDIA],
    "ebay": [AppCategory.SHOPPING],
    "electronic_arts": [AppCategory.GAMES],
    "epic_games": [AppCategory.GAMES],
    "etsy": [AppCategory.SHOPPING],
    "facebook": [AppCategory.SOCIAL_MEDIA],
    "facebook_messenger": [AppCategory.CHAT_MESSAGING],
    "gmail": [AppCategory.CHAT_MESSAGING],
    "google_hangouts": [AppCategory.CHAT_MESSAGING],
    "google_voice": [AppCategory.STREAMING],
    "hbo": [AppCategory.STREAMING],
    "hulu": [AppCategory.STREAMING],
    "iheartradio": [AppCategory.STREAMING],
    "instagram": [AppCategory.SOCIAL_MEDIA],
    "kik": [AppCategory.CHAT_MESSAGING],
    "last.fm": [AppCategory.STREAMING],
    "linkedin": [AppCategory.SOCIAL_MEDIA],
    "microsoft_outlook": [AppCategory.CHAT_MESSAGING],
    "microsoft_teams": [AppCategory.CHAT_MESSAGING],
    "minecraft": [AppCategory.GAMES],
    "netflix": [AppCategory.STREAMING],
    "nintendo": [AppCategory.GAMES],
    "okcupid": [AppCategory.ADULT],
    "pandora": [AppCategory.STREAMING],
    "pinterest": [AppCategory.SOCIAL_MEDIA],
    "playstation": [AppCategory.GAMES, AppCategory.SHOPPING],
    "plex": [AppCategory.STREAMING],
    "reddit": [
        AppCategory.ADULT,
        AppCategory.CHAT_MESSAGING,
        AppCategory.SOCIAL_MEDIA,
    ],
    "roblox": [AppCategory.GAMES],
    "signal": [AppCategory.CHAT_MESSAGING],
    "skype": [AppCategory.CHAT_MESSAGING, AppCategory.STREAMING],
    "slack": [AppCategory.CHAT_MESSAGING],
    "snapchat": [AppCategory.CHAT_MESSAGING],
    "soundcloud": [AppCategory.STREAMING],
    "spotify": [AppCategory.STREAMING],
    "steam": [AppCategory.GAMES, AppCategory.SHOPPING],
    "stream": [AppCategory.CHAT_MESSAGING],
    "target": [AppCategory.SHOPPING],
    "ticketmaster": [AppCategory.SHOPPING],
    "tiktok": [AppCategory.SOCIAL_MEDIA],
    "tinder": [AppCategory.ADULT, AppCategory.SOCIAL_MEDIA],
    "tumblr": [AppCategory.SOCIAL_MEDIA],
    "twitch": [AppCategory.GAMES, AppCategory.STREAMING],
    "twitter": [AppCategory.SOCIAL_MEDIA],
    "ubisoft": [AppCategory.GAMES],
    "vimeo": [AppCategory.STREAMING],
    "walmart": [AppCategory.SHOPPING],
    "wechat": [AppCategory.CHAT_MESSAGING],
    "whatsapp": [AppCategory.CHAT_MESSAGING],
    "xbox": [AppCategory.GAMES],
    "xbox_live": [AppCategory.GAMES],
    "yahoo_mail": [AppCategory.CHAT_MESSAGING],
    "youtube": [AppCategory.STREAMING],
    "zoom_video": [AppCategory.CHAT_MESSAGING],
}
