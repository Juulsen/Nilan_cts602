"""Shared config-entry setup for the Home Assistant integration tests."""

from __future__ import annotations

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nilan_cts602.const import DOMAIN

ENTRY_DATA = {
    "connection": "modbus_tcp",
    "host": "10.0.0.30",
    "port": 502,
    "device_id": 10,
    "scan_interval": 60,
    "request_delay": 0,
    "timeout": 5,
    "protocol_version": 9,
    "model_type": 13,
    "sw_version": "2.35.a",
    "probes": {},
}
UNIQUE_ID = "modbus_tcp:10.0.0.30:502:10"


def make_entry(*, unique_id: str = UNIQUE_ID, **overrides) -> MockConfigEntry:
    data = {**ENTRY_DATA, **overrides}
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id=unique_id,
        title="Loft Nilan Comfort 300LR",
        data=data,
        options={"plant": {}},
    )


def default_words(table: str, address: int, count: int) -> list[int]:
    words = [0] * count
    if table == "input" and address == 0:
        words[0] = 9
        if count > 1:
            words[1] = 2
    if table == "input" and address == 200:
        # T8 outdoor at 12.30 °C, T3 extract at 21.00 °C.
        if count > 4:
            words[4] = 1230
        if count > 1:
            words[1] = 2100
    if table == "holding" and address == 1000:
        words[0] = 13
    if table == "holding" and address == 1001 and count > 3:
        words[0] = 1
        words[1] = 3
        words[2] = 2
        words[3] = 2100
    if table == "holding" and address == 1200 and count > 3:
        words[1] = 1400
        words[3] = 2500
    return words
