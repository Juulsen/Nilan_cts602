# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Juulsen
"""Polling coordinator.

Fast blocks (temperatures, fans, alarms, bypass) run every cycle. Settings,
the panel text and the clock run on the first cycle and then every third
cycle, so the shared gateway is not polled harder than it needs to be.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta, tzinfo

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .catalog import read_blocks
from .const import (
    BLOCK_FAILURE_LIMIT,
    CONF_PLANT,
    CONF_PROTOCOL,
    CONF_SW_VERSION,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    INTEGRATION_AUTHOR,
    VERSION,
)
from .decode import BypassState, build_snapshot, next_bypass
from .decode import restore_bypass as apply_restored_bypass
from .modbus_client import (
    NilanConnectionError,
    NilanModbusClient,
    NilanModbusError,
    NilanTransportError,
)
from .plant import normalize_plant
from .settings import decode_raw, dependency_addresses, describe_value, iter_settings, plan_write
from .writes import WriteRejected

_LOGGER = logging.getLogger(__name__)


def configured_clock_zone(hass) -> tzinfo:
    """Zone for the controller's wall-clock digits.

    The CTS602 stores local time with no offset. ``get_default_time_zone()``
    is ``lru_cache``'d and can stay on UTC after ``now()`` is already
    ``+01:00``. Attaching that UTC labels the digits as UTC. Use the name
    from ``hass.config.time_zone`` instead.
    """

    from zoneinfo import ZoneInfo

    from homeassistant.util import dt as dt_util

    name = str(hass.config.time_zone)
    zone = dt_util.get_time_zone(name)
    if zone is not None:
        return zone
    return ZoneInfo(name)


def log_clock_zone_once(hass) -> None:
    """One setup line so the loaded version and clock zone are visible."""

    from .const import VERSION

    zone = configured_clock_zone(hass)
    name = str(hass.config.time_zone)
    offset = datetime.now(zone).strftime("%z")
    _LOGGER.warning(
        "Nilan CTS602 %s controller_time uses hass.config.time_zone=%s "
        "(%s, offset %s). Dashboard resource /nilan_cts602-static/nilan-card.js?v=%s",
        VERSION,
        name,
        getattr(zone, "key", zone),
        offset,
        VERSION,
    )


class NilanDataUpdateCoordinator(DataUpdateCoordinator[dict]):
    """One Comfort, one Modbus client, one poll at a time."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        entry,
        client: NilanModbusClient,
        update_interval: timedelta = DEFAULT_SCAN_INTERVAL,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=update_interval,
            always_update=True,
        )
        self.client = client
        self.entry = entry
        self._inputs: dict[int, int] = {}
        self._holdings: dict[int, int] = {}
        self._block_failures: dict[tuple[str, int, int], int] = {}
        self._bypass = BypassState()
        self._cycle = 0
        self._clock_logged = False
        self.clock_debug: dict = {}

    async def _async_setup(self) -> None:
        try:
            await self.client.async_connect()
        except NilanModbusError as err:
            raise UpdateFailed(str(err)) from err

    @property
    def protocol(self) -> int:
        raw = self._inputs.get(0, self.entry.data.get(CONF_PROTOCOL, 0))
        return int(raw or 0)

    def _plant(self) -> dict:
        stored = self.entry.options.get(CONF_PLANT)
        return normalize_plant(stored if isinstance(stored, dict) else None)

    async def _async_update_data(self) -> dict:
        self._cycle += 1
        include_slow = self._cycle == 1 or self._cycle % 3 == 0
        fresh_input: set[int] = set()
        fresh_holding: set[int] = set()
        failures = 0
        successes = 0
        abort_remaining = False
        for block in read_blocks(self.protocol, include_slow=include_slow):
            if abort_remaining:
                failures += 1
                self._note_block_failure(block)
                continue
            try:
                values = await self.client.async_read(block.table, block.address, block.count)
            except NilanModbusError as err:
                failures += 1
                self._note_block_failure(block)
                _LOGGER.debug(
                    "Skipped %s %s..%s on slave %s: %s",
                    block.table,
                    block.address,
                    block.end,
                    self.client.device_id,
                    err,
                )
                if isinstance(err, (NilanTransportError, NilanConnectionError)):
                    abort_remaining = True
                continue
            successes += 1
            self._block_failures.pop(self._block_key(block), None)
            target = self._inputs if block.table == "input" else self._holdings
            fresh = fresh_input if block.table == "input" else fresh_holding
            for offset, value in enumerate(values):
                address = block.address + offset
                target[address] = value
                fresh.add(address)

        if successes == 0:
            raise UpdateFailed(
                f"No reply from CTS602 slave {self.client.device_id} "
                f"({failures} requests failed)"
            )

        protocol = self.protocol
        if 102 in fresh_holding and 103 in fresh_holding:
            use_position = protocol >= 11 and 3000 in fresh_input
            self._bypass = next_bypass(
                self._bypass,
                open_relay=bool(self._holdings.get(102)),
                close_relay=bool(self._holdings.get(103)),
                position_register=self._inputs.get(3000) if use_position else None,
                use_position_register=use_position,
                now=datetime.now(UTC),
            )

        return self._snapshot(protocol)

    @staticmethod
    def _block_key(block) -> tuple[str, int, int]:
        return (block.table, block.address, block.count)

    def _note_block_failure(self, block) -> None:
        """Keep one miss. After BLOCK_FAILURE_LIMIT misses, drop the cached words."""

        key = self._block_key(block)
        count = self._block_failures.get(key, 0) + 1
        self._block_failures[key] = count
        if count < BLOCK_FAILURE_LIMIT:
            return
        target = self._inputs if block.table == "input" else self._holdings
        for address in range(block.address, block.end + 1):
            target.pop(address, None)

    def restore_bypass(self, *, position: str, last_pulse: dict | None) -> None:
        """Apply a position saved by RestoreEntity. A live pulse wins."""

        updated = apply_restored_bypass(self._bypass, position=position, last_pulse=last_pulse)
        if updated is self._bypass:
            return
        self._bypass = updated
        if isinstance(self.data, dict):
            self.async_set_updated_data(self._snapshot(self.protocol))

    def _snapshot(self, protocol: int) -> dict:
        snapshot = build_snapshot(
            inputs=self._inputs,
            holdings=self._holdings,
            protocol=protocol,
            bypass_position=self._bypass.position,
            bypass=self._bypass,
            plant=self._plant(),
            clock_tz=configured_clock_zone(self.hass),
        )
        if not snapshot.get("sw_version"):
            snapshot["sw_version"] = self.entry.data.get(CONF_SW_VERSION)
        plant = self._plant()
        points = snapshot.setdefault("points", {})
        for spec in iter_settings(plant, protocol=protocol):
            if spec.kind == "button":
                points[spec.key] = {
                    "value": None,
                    "available": True,
                    "register": spec.register,
                    "address": spec.address,
                    "risk": spec.risk,
                    "experimental": spec.experimental,
                }
                continue
            if spec.address not in self._holdings:
                points[spec.key] = {"value": None, "available": False, "register": spec.register, "address": spec.address}
                continue
            raw = self._holdings[spec.address]
            points[spec.key] = {
                "value": decode_raw(spec, raw),
                "available": decode_raw(spec, raw) is not None,
                "raw_value": raw,
                "register": spec.register,
                "address": spec.address,
                "risk": spec.risk,
                "experimental": spec.experimental,
                "read_only": False,
            }
        snapshot["author"] = INTEGRATION_AUTHOR
        self._record_clock(snapshot)
        return snapshot

    def _record_clock(self, snapshot: dict) -> None:
        """Remember the wall-clock digits and the UTC state for diagnostics."""

        zone = configured_clock_zone(self.hass)
        registers = [self._holdings.get(address) for address in range(300, 306)]
        point = (snapshot.get("points") or {}).get("controller_time") or {}
        raw = point.get("value") if isinstance(point, dict) else None
        naive = None
        utc_value = None
        if isinstance(raw, str) and raw:
            wall = datetime.fromisoformat(raw).replace(tzinfo=None)
            naive = wall.strftime("%Y-%m-%d %H:%M:%S")
            utc_value = wall.replace(tzinfo=zone).astimezone(UTC).isoformat(timespec="seconds")
            attributes = point.setdefault("attributes", {})
            attributes["raw_wall_clock"] = naive
            attributes["integration_version"] = VERSION
            attributes["tz_used"] = getattr(zone, "key", None) or str(zone)
        self.clock_debug = {
            "registers": registers,
            "naive_wall_clock": naive,
            "tz_used": getattr(zone, "key", None) or str(zone),
            "tz_offset": datetime.now(zone).strftime("%z"),
            "utc_value": utc_value,
        }
        if not self._clock_logged:
            self._clock_logged = True
            _LOGGER.warning(
                "Nilan CTS602 %s controller_time H300-H305 "
                "(second, minute, hour, day, month, year)=%s wall=%s tz=%s utc=%s",
                VERSION,
                registers,
                naive,
                self.clock_debug["tz_used"],
                utc_value,
            )

    async def async_write_setting(self, key: str, value, *, actor: str = "") -> dict:
        """Write one allowlisted setting and require the unit to read it back."""

        plant = self._plant()
        spec, words = plan_write(
            key,
            value,
            plant=plant,
            protocol=self.protocol,
            holdings=self._holdings,
        )
        if spec.kind != "button" and spec.address not in self._holdings:
            raise WriteRejected(f"{spec.name_da} kan ikke skrives, fordi registret ikke er læst")
        for address in dependency_addresses(spec):
            if address not in self._holdings:
                raise WriteRejected("Afhængige registre er ikke læst. Skrivningen er stoppet.")
        previous = None
        if spec.address in self._holdings and spec.kind != "button":
            previous = decode_raw(spec, self._holdings[spec.address])
        stored = await self.client.async_write_and_read_back(
            spec.address,
            words,
            experimental_enabled=bool(plant.get("experimental")),
            protocol=self.protocol,
            settle_seconds=0.5,
        )
        for offset, word in enumerate(stored):
            self._holdings[spec.address + offset] = word
        self.async_set_updated_data(self._snapshot(self.protocol))
        shown = describe_value(spec, value)
        before = describe_value(spec, previous) if previous is not None else "—"
        who = actor or "Home Assistant"
        message = f"{who} ændrede {spec.name_da} {before} → {shown} ({spec.register})"
        _LOGGER.info(message)
        self._logbook(message, spec.key)
        return {"ok": True, "message": message, "stored": stored, "read_back": shown}

    def _logbook(self, message: str, key: str) -> None:
        try:
            from homeassistant.components.logbook import async_log_entry
        except Exception:
            return
        try:
            async_log_entry(self.hass, INTEGRATION_AUTHOR, message, DOMAIN, f"{DOMAIN}.{key}")
        except Exception:
            _LOGGER.debug("Could not write the logbook entry", exc_info=True)

    async def async_shutdown(self) -> None:
        await super().async_shutdown()
        await self.client.async_close()
