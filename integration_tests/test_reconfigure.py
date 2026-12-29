"""Reconfigure must accept the same gateway and slave as the current entry."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import SOURCE_RECONFIGURE
from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components.nilan_cts602.const import DOMAIN

from helpers import UNIQUE_ID, default_words, make_entry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

_IDENTITY = {
    "protocol_version": 9,
    "model_type": 13,
    "model_name": "COMFORT",
    "sw_version": "2.35.a",
    "probes": {},
}

_SAME = {
    "connection": "modbus_tcp",
    "host": "10.0.0.30",
    "port": 502,
    "serial_port": "/dev/ttyUSB0",
    "device_id": 10,
    "scan_interval": 60,
    "timeout": 5,
    "request_delay": 0.15,
}


async def test_reconfigure_same_host_port_slave_succeeds(hass) -> None:
    entry = make_entry()
    entry.add_to_hass(hass)

    async def _read(table: str, address: int, count: int) -> list[int]:
        return default_words(table, address, count)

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
            "custom_components.nilan_cts602.config_flow.read_identity",
            new=AsyncMock(return_value=_IDENTITY),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
        )
        assert result["type"] == FlowResultType.FORM
        result = await hass.config_entries.flow.async_configure(result["flow_id"], _SAME)
        await hass.async_block_till_done()

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.unique_id == UNIQUE_ID
    assert entry.data["host"] == "10.0.0.30"
    assert entry.data["device_id"] == 10


async def test_reconfigure_rejects_another_entry_on_the_same_slave(hass) -> None:
    first = make_entry()
    first.add_to_hass(hass)
    second = make_entry(host="10.0.0.31", unique_id="modbus_tcp:10.0.0.31:502:10")
    second.add_to_hass(hass)

    async def _read(table: str, address: int, count: int) -> list[int]:
        return default_words(table, address, count)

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
            "custom_components.nilan_cts602.config_flow.read_identity",
            new=AsyncMock(return_value=_IDENTITY),
        ),
    ):
        assert await hass.config_entries.async_setup(first.entry_id)
        await hass.async_block_till_done()
        assert second.unique_id == "modbus_tcp:10.0.0.31:502:10"
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_RECONFIGURE, "entry_id": second.entry_id},
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {**_SAME, "host": "10.0.0.30"},
        )

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"
