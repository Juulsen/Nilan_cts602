# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Juulsen
"""Diagnostics for one CTS602 config entry.

The host is never included. The clock block is what the running process
actually used, so a wrong controller_time state can be checked without logs.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import VERSION

_REDACTED = "**REDACTED**"


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry,
) -> dict[str, Any]:
    """Return redacted diagnostics for this config entry."""

    coordinator = entry.runtime_data.coordinator
    clock = dict(getattr(coordinator, "clock_debug", None) or {})
    data = entry.data if isinstance(entry.data, dict) else {}
    return {
        "integration_version": VERSION,
        "config_time_zone": hass.config.time_zone,
        "tz_used": clock.get("tz_used"),
        "tz_offset": clock.get("tz_offset"),
        "raw_holding_h300_h305": clock.get("registers"),
        "naive_wall_clock": clock.get("naive_wall_clock"),
        "utc_value": clock.get("utc_value"),
        "connection": data.get("connection"),
        "host": _REDACTED,
        "serial_port": _REDACTED if data.get("serial_port") else None,
        "device_id": data.get("device_id"),
        "protocol_version": data.get("protocol_version"),
        "sw_version": data.get("sw_version"),
    }
