"""The Pi Roam Voice integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .activity import ConversationActivityTracker
from .api import PiRoamApiClient
from .const import DOMAIN
from .coordinator import PiRoamDiagnosticsCoordinator

_LOGGER = logging.getLogger(__name__)
PLATFORMS: tuple[Platform, ...] = (
    Platform.CONVERSATION,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Pi Roam Voice from a config entry."""
    session = async_get_clientsession(hass)

    client = PiRoamApiClient(session, entry.data["url"], entry.data["token"])
    hass.data.setdefault(DOMAIN, {})
    coordinator = PiRoamDiagnosticsCoordinator(hass, entry, client)
    conversation_activity = ConversationActivityTracker(hass, entry.entry_id)
    entry.async_on_unload(conversation_activity.shutdown)

    hass.data[DOMAIN][entry.entry_id] = {
        "client": client,
        "coordinator": coordinator,
        "conversation_activity": conversation_activity,
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    # A slow or black-holed diagnostics endpoint must not delay the conversation agent.
    entry.async_create_background_task(
        hass,
        coordinator.async_refresh(),
        f"PiRoam diagnostics initial refresh ({entry.entry_id})",
        eager_start=False,
    )

    _LOGGER.info("Pi Roam Voice set up successfully")
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        if not hass.data[DOMAIN]:
            hass.data.pop(DOMAIN, None)

    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options update — reload the integration."""
    await hass.config_entries.async_reload(entry.entry_id)
