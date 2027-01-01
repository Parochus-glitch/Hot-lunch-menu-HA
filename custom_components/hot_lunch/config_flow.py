"""Config flow: single instance; user supplies the menu page URL."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries

from .const import CONF_KEYWORDS, CONF_URL, DEFAULT_KEYWORDS, DOMAIN


class HotLunchConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is not None:
            return self.async_create_entry(
                title="Hot Lunch",
                data={
                    CONF_URL: user_input[CONF_URL].strip(),
                    CONF_KEYWORDS: user_input.get(CONF_KEYWORDS, DEFAULT_KEYWORDS).strip() or DEFAULT_KEYWORDS,
                }
            )
        schema = vol.Schema(
            {
                vol.Required(CONF_URL): str,
                vol.Optional(CONF_KEYWORDS, default=DEFAULT_KEYWORDS): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)
