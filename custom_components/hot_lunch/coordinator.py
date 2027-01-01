"""Coordinator: weekly network check, daily answers from the JSON cache."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import CACHE_FILE, DOMAIN, FETCH_INTERVAL_DAYS
from .parser import find_menu_pdf, next_lunch, parse_menu_pdf

_LOGGER = logging.getLogger(__name__)


class HotLunchCoordinator(DataUpdateCoordinator[dict]):
    """Ticks hourly (local only); touches the network at most weekly."""

    def __init__(self, hass: HomeAssistant, url: str, keywords: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=1),
        )
        self._url = url
        self._keywords = keywords
        self._cache_path = Path(hass.config.path(CACHE_FILE))
        self._cache: dict = {}

    async def _async_load_cache(self) -> None:
        if self._cache:
            return
        try:
            text = await self.hass.async_add_executor_job(
                self._cache_path.read_text, "utf-8"
            )
            self._cache = json.loads(text)
        except (OSError, ValueError):
            self._cache = {}

    def _cache_is_fresh(self) -> bool:
        fetched = self._cache.get("fetched_at")
        if not fetched or not self._cache.get("menu"):
            return False
        try:
            fetched_at = datetime.fromisoformat(fetched)
        except ValueError:
            return False
        if dt_util.now() - fetched_at >= timedelta(days=FETCH_INTERVAL_DAYS):
            return False
        # Fresh only while the cache still contains an upcoming lunch;
        # near month end this forces an early check for the new PDF.
        return next_lunch(self._cache["menu"], dt_util.now().date()) is not None

    async def _async_fetch(self) -> dict:
        session = async_get_clientsession(self.hass)
        async with session.get(self._url) as resp:
            resp.raise_for_status()
            html = await resp.text()
        pdf_url = find_menu_pdf(html, self._url, self._keywords)
        if not pdf_url:
            raise UpdateFailed("menu PDF link not found on page")
        if pdf_url == self._cache.get("source_url") and self._cache.get("menu"):
            # Same PDF as last time: just renew the freshness stamp.
            self._cache["fetched_at"] = dt_util.now().isoformat()
            await self._async_save_cache()
            return self._cache
        async with session.get(pdf_url) as resp:
            resp.raise_for_status()
            data = await resp.read()
        menu = await self.hass.async_add_executor_job(
            parse_menu_pdf, data, pdf_url, dt_util.now().date()
        )
        self._cache = {
            "source_url": pdf_url,
            "fetched_at": dt_util.now().isoformat(),
            "menu": menu,
        }
        await self._async_save_cache()
        _LOGGER.info("Hot lunch menu updated from %s (%d days)", pdf_url, len(menu))
        return self._cache

    async def _async_save_cache(self) -> None:
        try:
            await self.hass.async_add_executor_job(
                self._cache_path.write_text,
                json.dumps(self._cache, indent=2),
                "utf-8",
            )
        except OSError as err:
            _LOGGER.warning("Could not write hot lunch cache: %s", err)

    async def _async_update_data(self) -> dict:
        await self._async_load_cache()
        if self._cache_is_fresh():
            return self._cache
        try:
            return await self._async_fetch()
        except Exception as err:  # keep serving the stale cache, never garbage
            if self._cache.get("menu"):
                _LOGGER.warning(
                    "Hot lunch refresh failed (%s); serving cached menu", err
                )
                return self._cache
            raise UpdateFailed(f"hot lunch fetch failed: {err}") from err
