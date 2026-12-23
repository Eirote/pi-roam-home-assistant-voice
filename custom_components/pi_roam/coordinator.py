"""Shared diagnostics polling for Pi Roam Voice."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import PiRoamApiClient, PiRoamAuthError, PiRoamConnectionError
from .const import (
    DIAGNOSTICS_SCAN_INTERVAL_SECONDS,
    ERROR_CATEGORY_AUTH,
    ERROR_CATEGORY_UNREACHABLE,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True, frozen=True)
class PiRoamDiagnosticsData:
    """Whitelisted diagnostic snapshot; never stores raw API payloads."""

    connected: bool
    latency_ms: int | None
    last_successful_connection: datetime | None
    error_category: str | None


def _offline(
    previous: PiRoamDiagnosticsData | None,
    error_category: str | None,
) -> PiRoamDiagnosticsData:
    return PiRoamDiagnosticsData(
        connected=False,
        latency_ms=None,
        last_successful_connection=(
            previous.last_successful_connection if previous else None
        ),
        error_category=error_category,
    )


def _offline_for_exception(
    previous: PiRoamDiagnosticsData | None,
    err: Exception,
) -> PiRoamDiagnosticsData:
    if isinstance(err, PiRoamAuthError):
        category = ERROR_CATEGORY_AUTH
    elif isinstance(err, PiRoamConnectionError):
        category = getattr(err, "error_category", ERROR_CATEGORY_UNREACHABLE)
    else:
        category = ERROR_CATEGORY_UNREACHABLE
    _LOGGER.debug("PiRoam diagnostics connection failed: %s", category)
    return _offline(previous, category)


class PiRoamDiagnosticsCoordinator(DataUpdateCoordinator[PiRoamDiagnosticsData]):
    """Poll authenticated PiRoam reachability."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: PiRoamApiClient,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{getattr(entry, 'title', None) or 'Pi Roam Voice'} diagnostics",
            update_interval=timedelta(seconds=DIAGNOSTICS_SCAN_INTERVAL_SECONDS),
            config_entry=entry,
        )
        self.entry = entry
        self.client = client
        self.data = _offline(None, None)

    async def _async_update_data(self) -> PiRoamDiagnosticsData:
        previous = self.data if isinstance(self.data, PiRoamDiagnosticsData) else None
        started = time.monotonic()
        try:
            await self.client.async_check_connection()
        except PiRoamConnectionError as err:
            return _offline_for_exception(previous, err)

        latency_ms = max(0, round((time.monotonic() - started) * 1000))
        last_successful_connection = (
            previous.last_successful_connection if previous else None
        )
        if (
            last_successful_connection is None
            or not previous.connected
            or not self.last_update_success
        ):
            last_successful_connection = datetime.now(UTC)

        return PiRoamDiagnosticsData(
            connected=True,
            latency_ms=latency_ms,
            last_successful_connection=last_successful_connection,
            error_category=None,
        )
