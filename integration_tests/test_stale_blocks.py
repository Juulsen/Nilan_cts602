"""A failed register block must not keep stale values forever."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.nilan_cts602.const import BLOCK_FAILURE_LIMIT, DOMAIN
from custom_components.nilan_cts602.modbus_client import NilanReadError
from custom_components.nilan_cts602.writes import WriteRejected

from helpers import UNIQUE_ID, default_words, make_entry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_failed_input_block_drops_values_after_three_misses(hass) -> None:
    fail_temps = {"on": False}

    async def _read(table: str, address: int, count: int) -> list[int]:
        if fail_temps["on"] and table == "input" and address == 200:
            raise NilanReadError("input 200 down")
        return default_words(table, address, count)

    entry = make_entry()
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
        patch(
            "custom_components.nilan_cts602.modbus_client.NilanModbusClient.async_write_and_read_back",
            new=AsyncMock(return_value=[1400]),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        registry = er.async_get(hass)
        outdoor_id = registry.async_get_entity_id("sensor", DOMAIN, f"{UNIQUE_ID}_t8_outdoor")
        protocol_id = registry.async_get_entity_id("sensor", DOMAIN, f"{UNIQUE_ID}_protocol_version")
        assert outdoor_id is not None
        assert protocol_id is not None
        assert hass.states.get(outdoor_id).state not in ("unavailable", "unknown")
        assert hass.states.get(protocol_id).state not in ("unavailable", "unknown")

        coordinator = entry.runtime_data.coordinator
        fail_temps["on"] = True
        for _ in range(BLOCK_FAILURE_LIMIT - 1):
            await coordinator.async_refresh()
            await hass.async_block_till_done()
            assert hass.states.get(outdoor_id).state not in ("unavailable", "unknown")

        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(outdoor_id).state == "unavailable"
        assert hass.states.get(protocol_id).state not in ("unavailable", "unknown")
        assert 200 not in coordinator._inputs

        coordinator._holdings.pop(1203, None)
        coordinator._holdings[1201] = 1400
        with pytest.raises(WriteRejected):
            await coordinator.async_write_setting("ctrl_supply_min_summer", 15)

        fail_temps["on"] = False
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(outdoor_id).state not in ("unavailable", "unknown")
        assert 200 in coordinator._inputs
