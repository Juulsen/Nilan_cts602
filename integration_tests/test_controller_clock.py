"""Config-entry setup through Home Assistant, not a direct native_value call.

Holding registers 300-305 are the controller's local wall clock. For
04:59:47 on 9 Dec 2026 in Europe/Copenhagen, the timestamp state Home
Assistant stores must be 03:59:47Z. The wrong state is those digits with
+00:00.
"""

from __future__ import annotations

import logging
from unittest.mock import AsyncMock, patch

from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nilan_cts602.const import DOMAIN, VERSION
from custom_components.nilan_cts602.diagnostics import async_get_config_entry_diagnostics

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

# 2026-12-09 04:59:47 local. Winter offset in Copenhagen is +01:00.
_CLOCK = {300: 47, 301: 59, 302: 4, 303: 9, 304: 12, 305: 26}
_EXPECTED_UTC = "2026-12-09T03:59:47+00:00"
_UNIQUE = "modbus_tcp:10.0.0.30:502:10_controller_time"


async def _read(table: str, address: int, count: int) -> list[int]:
    words = [0] * count
    if table == "input" and address == 0:
        words[0] = 9
    if table == "holding":
        for offset in range(count):
            if (value := _CLOCK.get(address + offset)) is not None:
                words[offset] = value
    return words


async def test_controller_clock_state_is_utc(hass, caplog) -> None:
    """The entity state is UTC, not the wall-clock digits labeled +00:00."""

    caplog.set_level(logging.WARNING)
    await hass.config.async_set_time_zone("Europe/Copenhagen")
    assert hass.config.time_zone == "Europe/Copenhagen"

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="modbus_tcp:10.0.0.30:502:10",
        title="Loft Nilan Comfort 300LR",
        data={
            "connection": "modbus_tcp",
            "host": "10.0.0.30",
            "port": 502,
            "device_id": 10,
            "scan_interval": 60,
            "request_delay": 0,
            "protocol_version": 9,
            "model_type": 13,
            "sw_version": "2.35.a",
            "probes": {},
        },
        options={"plant": {}},
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.nilan_cts602.modbus_client.NilanModbusClient.async_connect",
            new=AsyncMock(return_value=None),
        ),
        patch(
            "custom_components.nilan_cts602.modbus_client.NilanModbusClient.async_read",
            new=AsyncMock(side_effect=_read),
        ),
        patch(
            "custom_components.nilan_cts602.modbus_client.NilanModbusClient.async_close",
            new=AsyncMock(return_value=None),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, _UNIQUE)
    assert entity_id is not None, [e.unique_id for e in registry.entities.values()]
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state != "2026-12-09T04:59:47+00:00"
    assert state.state == _EXPECTED_UTC, (
        f"{entity_id} state {state.state!r} attributes {state.attributes}"
    )
    assert state.attributes["raw_wall_clock"] == "2026-12-09 04:59:47"
    assert state.attributes["integration_version"] == VERSION
    assert state.attributes["tz_used"] == "Europe/Copenhagen"
    assert f"Nilan CTS602 {VERSION}" in caplog.text

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["integration_version"] == VERSION
    assert diagnostics["config_time_zone"] == "Europe/Copenhagen"
    assert diagnostics["tz_used"] == "Europe/Copenhagen"
    assert diagnostics["raw_holding_h300_h305"] == [47, 59, 4, 9, 12, 26]
    assert diagnostics["naive_wall_clock"] == "2026-12-09 04:59:47"
    assert diagnostics["utc_value"] == _EXPECTED_UTC
    assert diagnostics["host"] == "**REDACTED**"
    assert "10.0.0.30" not in str(diagnostics)
