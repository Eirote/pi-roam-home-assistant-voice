"""Diagnostic sensors for Pi Roam Voice."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any, ClassVar

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .activity import CONVERSATION_RESULTS
from .const import DOMAIN
from .entity import PiRoamConversationActivityEntity, PiRoamDiagnosticsEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: Callable[[list[Any]], None],
) -> None:
    """Set up PiRoam diagnostic sensors."""
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    conversation_activity = hass.data[DOMAIN][entry.entry_id]["conversation_activity"]
    async_add_entities(
        [
            PiRoamApiLatencySensor(coordinator, entry),
            PiRoamLastSuccessfulConnectionSensor(coordinator, entry),
            PiRoamActiveConversationRequestsSensor(conversation_activity, entry),
            PiRoamLastConversationDurationSensor(conversation_activity, entry),
            PiRoamLastConversationResultSensor(conversation_activity, entry),
        ]
    )


class PiRoamActiveConversationRequestsSensor(
    PiRoamConversationActivityEntity, SensorEntity
):
    """Number of HA-origin requests in flight."""

    def __init__(self, conversation_activity, entry: ConfigEntry) -> None:
        super().__init__(conversation_activity, entry, "active_conversation_requests")

    @property
    def native_value(self) -> int:
        return self.conversation_activity.active_request_count


class PiRoamLastConversationDurationSensor(
    PiRoamConversationActivityEntity, SensorEntity
):
    """Elapsed local wall-clock time of most recently finished HA request."""

    _attr_native_unit_of_measurement = "s"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, conversation_activity, entry: ConfigEntry) -> None:
        super().__init__(conversation_activity, entry, "last_conversation_duration")

    @property
    def available(self) -> bool:
        return self.conversation_activity.last_request_duration_seconds is not None

    @property
    def native_value(self) -> float | None:
        return self.conversation_activity.last_request_duration_seconds


class PiRoamLastConversationResultSensor(
    PiRoamConversationActivityEntity, SensorEntity
):
    """Outcome of most recently finished HA request."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options: ClassVar[list[str]] = list(CONVERSATION_RESULTS)

    def __init__(self, conversation_activity, entry: ConfigEntry) -> None:
        super().__init__(conversation_activity, entry, "last_conversation_result")

    @property
    def available(self) -> bool:
        return self.conversation_activity.last_request_result is not None

    @property
    def native_value(self) -> str | None:
        return self.conversation_activity.last_request_result


class PiRoamApiLatencySensor(PiRoamDiagnosticsEntity, SensorEntity):
    """Duration of the authenticated connection probe, not model latency."""

    _attr_native_unit_of_measurement = "ms"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "api_latency")

    @property
    def available(self) -> bool:
        data = self.diagnostics
        return bool(data and data.connected and data.latency_ms is not None)

    @property
    def native_value(self) -> int | None:
        data = self.diagnostics
        if data and data.connected:
            return data.latency_ms
        return None


class PiRoamLastSuccessfulConnectionSensor(PiRoamDiagnosticsEntity, SensorEntity):
    """UTC timestamp of the last successful authenticated connection."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "last_successful_connection")

    @property
    def available(self) -> bool:
        data = self.diagnostics
        return bool(data and data.last_successful_connection is not None)

    @property
    def native_value(self) -> datetime | None:
        data = self.diagnostics
        if data:
            return data.last_successful_connection
        return None
