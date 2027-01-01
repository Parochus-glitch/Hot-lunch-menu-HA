"""sensor.next_hot_lunch."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN, ROLLOVER_HOUR
from .coordinator import HotLunchCoordinator
from .parser import format_lunch, next_lunch


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([NextHotLunchSensor(coordinator, entry)])


class NextHotLunchSensor(CoordinatorEntity[HotLunchCoordinator], SensorEntity):
    """State: "Mon Jan 4 — Pizza / Tomato Soup"."""

    _attr_name = "Next hot lunch"
    _attr_icon = "mdi:food"

    def __init__(self, coordinator: HotLunchCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_next_hot_lunch"

    def _next(self):
        menu = (self.coordinator.data or {}).get("menu", {})
        now = dt_util.now()
        # Before the rollover hour today's lunch is still "next"; after it,
        # show the following school day.
        return next_lunch(menu, now.date(), include_today=now.hour < ROLLOVER_HOUR)

    @property
    def native_value(self) -> str | None:
        result = self._next()
        if result is None:
            return None
        day, entree = result
        return format_lunch(day, entree)

    @property
    def extra_state_attributes(self) -> dict:
        data = self.coordinator.data or {}
        result = self._next()
        attrs = {
            "source_url": data.get("source_url"),
            "fetched_at": data.get("fetched_at"),
            "menu": data.get("menu", {}),
        }
        if result is not None:
            attrs["next_date"] = result[0].isoformat()
            attrs["entree"] = result[1]
        return attrs
