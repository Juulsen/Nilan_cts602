"""A silent slave must not keep the shared gateway busy for every block."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from custom_components.nilan_cts602.catalog import read_blocks
from custom_components.nilan_cts602.modbus_client import NilanTransportError

from helpers import default_words, make_entry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_poll_stops_at_the_first_timeout(hass) -> None:
    calls: list[tuple[str, int]] = []

    async def _read(table: str, address: int, count: int) -> list[int]:
        calls.append((table, address))
        if len(calls) == 1:
            return default_words(table, address, count)
        raise NilanTransportError("slave silent")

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
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        coordinator = entry.runtime_data.coordinator
        planned = len(read_blocks(9, include_slow=False))
        calls.clear()
        await coordinator.async_refresh()
        await hass.async_block_till_done()

    assert len(calls) == 2
    assert len(calls) < planned
    assert coordinator.client._gateway.lock.locked() is False
