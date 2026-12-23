"""Set up and reconfigure Pi Roam Voice from Home Assistant."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import PiRoamApiClient, PiRoamAuthError, PiRoamConnectionError, normalize_url
from .const import DOMAIN


class PiRoamConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return VoiceOptions()

    async def async_step_user(self, user_input=None):
        return await self._connection("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        return await self._connection("reconfigure", user_input)

    async def _connection(self, step, data):
        errors = {}
        entry = self._get_reconfigure_entry() if step == "reconfigure" else None
        if data is not None:
            try:
                url = normalize_url(data["url"])
                token = data["token"].strip()
                await PiRoamApiClient(
                    async_get_clientsession(self.hass), url, token
                ).async_check_connection()
            except ValueError:
                errors["url"] = "invalid_url"
            except PiRoamAuthError:
                errors["base"] = "invalid_auth"
            except PiRoamConnectionError as err:
                errors["base"] = (
                    "unsupported"
                    if err.error_category == "unsupported"
                    else "cannot_connect"
                )
            else:
                settings = {"url": url, "token": token}
                self._async_abort_entries_match({"url": url})
                if entry:
                    return self.async_update_reload_and_abort(
                        entry, data_updates=settings
                    )
                return self.async_create_entry(title="Pi Roam Voice", data=settings)
        return self.async_show_form(
            step_id=step,
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "url",
                        default=(data or (entry.data if entry else {})).get("url", ""),
                    ): str,
                    vol.Required("token"): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD
                        )
                    ),
                }
            ),
        )


class VoiceOptions(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "follow_up",
                        default=self.config_entry.options.get("follow_up", "auto"),
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=["off", "auto", "always"],
                            translation_key="follow_up",
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
        )
