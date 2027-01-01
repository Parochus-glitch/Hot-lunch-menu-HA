"""Constants for the Hot Lunch integration."""

DOMAIN = "hot_lunch"
CONF_URL = "url"
CONF_KEYWORDS = "keywords"
DEFAULT_KEYWORDS = "elementary lunch"
CACHE_FILE = "hot_lunch_cache.json"
# Network check at most weekly; the cached month is served in between.
FETCH_INTERVAL_DAYS = 7
# After this local hour, "next lunch" rolls to the following school day.
ROLLOVER_HOUR = 13
